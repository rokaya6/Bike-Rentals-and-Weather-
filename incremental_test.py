
import os
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text, Table, MetaData
from sqlalchemy.dialects.postgresql import insert

project = Path(
    os.environ.get(
        "BIKE_PROJECT_DIR",
        str(Path(__file__).resolve().parent)))

incremental_folder = project / "incremental_demo"
bronze = project / "data" / "bronze"
silver = project / "data" / "silver"
quality = project / "data" / "quality"
incremental_folder.mkdir(parents=True, exist_ok=True)
quality.mkdir(parents=True, exist_ok=True)
source_file = incremental_folder / "source.csv"
incoming_file = incremental_folder / "incoming.csv"
raw_file = bronze / "hour.csv"
weather_file = silver / "weather.parquet"

for file in [raw_file, weather_file]:
    if not file.exists():
        raise FileNotFoundError(f"Missing file: {file}")

engine = create_engine(
    os.environ.get("DATABASE_URL",
        "postgresql+psycopg2:///bike_weather"))

def run_incremental():
    source = pd.read_csv(source_file)
    with engine.begin() as connection:
        last_id = connection.execute(
            text("""
                SELECT last_id
                FROM incremental_demo.watermarks
                WHERE source_name = 'bikes'
                FOR UPDATE
            """)).scalar_one()

        new_rows = source[source["instant"] > last_id].copy()

        print("Previous watermark:", last_id)
        print("New source rows:", len(new_rows))
        if new_rows.empty:
            print("No new rows to load")
            return 0

        new_rows.to_csv(
            bronze / f"bikes_incremental_{int(new_rows['instant'].max())}.csv",
            index=False)

        new_rows["dteday"] = pd.to_datetime(
            new_rows["dteday"], errors="coerce")

        new_rows["datetime"] = (
            new_rows["dteday"]
            + pd.to_timedelta(new_rows["hr"], unit="h"))

        checks = [
            new_rows["instant"].notna().all(),
            new_rows["instant"].is_unique,
            new_rows["datetime"].notna().all(),
            new_rows["datetime"].is_unique,
            new_rows["hr"].between(0, 23).all(),
            (new_rows[["casual", "registered", "cnt"]] >= 0).all().all(),
            (new_rows["cnt"]
                == new_rows["casual"] + new_rows["registered"]).all(),
            new_rows["hum"].between(0, 1).all()]

        if not all(checks):
            raise ValueError("New bike rows failed quality checks")

        weather_lookup = pd.read_parquet(weather_file)
        batch = new_rows.merge(
            weather_lookup,
            on="datetime",
            how="left",
            validate="one_to_one")

        weather_columns = [
            "temperature_2m",
            "precipitation",
            "wind_speed_10m"]

        if batch[weather_columns].isna().any().any():
            raise ValueError("Missing weather for new bike rows")

        batch["date_key"] = (batch["datetime"].dt.strftime("%Y%m%d").astype(int))
        batch["hour_key"] = batch["hr"]
        batch = batch.rename(
            columns={"instant": "rental_id"})
        target = Table(
            "fact_bike_rentals",
            MetaData(),
            schema="incremental_demo",
            autoload_with=connection)

        batch = batch[list(target.columns.keys())]
        statement = insert(target)
        statement = statement.on_conflict_do_update(
            index_elements=["rental_id"],
            set_={
                column.name: statement.excluded[column.name]
                for column in target.columns
                if column.name != "rental_id"})

        connection.execute(statement,
            batch.to_dict(orient="records"))

        new_watermark = int(new_rows["instant"].max())
        connection.execute(
            text("""
                UPDATE incremental_demo.watermarks
                SET last_id = :last_id,
                    updated_at = CURRENT_TIMESTAMP
                WHERE source_name = 'bikes'
            """),
            {"last_id": new_watermark})

    print("Loaded rows:", len(batch))
    print("New watermark:", new_watermark)
    return len(batch)

def count_rows():
    query = """
    SELECT COUNT(*) AS total
    FROM incremental_demo.fact_bike_rentals
    """

    return int(pd.read_sql(query, engine)["total"].iloc[0])

def main():
    raw = pd.read_csv(raw_file)
    if raw.empty or raw["dteday"].isna().any():
        raise ValueError("Source dates are missing or source is empty")

    if raw["instant"].isna().any() or not raw["instant"].is_unique:
        raise ValueError("Source IDs must be present and unique")

    last_day = raw["dteday"].max()
    initial = raw[raw["dteday"] < last_day].copy()
    incoming = raw[raw["dteday"] == last_day].copy()

    if initial.empty or incoming.empty:
        raise ValueError("Both test batches must contain rows")

    if initial["instant"].max() >= incoming["instant"].min():
        raise ValueError("New batch IDs must follow initial batch IDs")

    initial.to_csv(source_file, index=False)
    incoming.to_csv(incoming_file, index=False)

    print("Initial source rows:", len(initial))
    print("New batch rows:", len(incoming))
    print("New batch date:", last_day)

    setup_sql = """
    CREATE SCHEMA IF NOT EXISTS incremental_demo;

    CREATE TABLE IF NOT EXISTS incremental_demo.fact_bike_rentals (
        LIKE public.fact_bike_rentals INCLUDING ALL,
        FOREIGN KEY (date_key)
            REFERENCES public.dim_date(date_key),
        FOREIGN KEY (hour_key)
            REFERENCES public.dim_hour(hour_key));

    CREATE TABLE IF NOT EXISTS incremental_demo.watermarks (
        source_name TEXT PRIMARY KEY,
        last_id INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMP WITH TIME ZONE
            DEFAULT CURRENT_TIMESTAMP);

    INSERT INTO incremental_demo.watermarks (source_name, last_id)
    VALUES ('bikes', 0)
    ON CONFLICT (source_name) DO NOTHING;

    TRUNCATE TABLE incremental_demo.fact_bike_rentals;
    UPDATE incremental_demo.watermarks
    SET last_id = 0,
        updated_at = CURRENT_TIMESTAMP
    WHERE source_name = 'bikes';
    """

    with engine.begin() as connection:
        connection.execute(text(setup_sql))

    print("\nStage 1: Initial load")
    first_loaded = run_incremental()
    first_count = count_rows()

    updated_source = pd.concat(
        [initial, incoming], ignore_index=True)

    updated_source.to_csv(source_file, index=False)

    print("\nStage 2: New batch")
    new_loaded = run_incremental()
    second_count = count_rows()

    print("\nStage 3: Repeat without new data")
    repeat_loaded = run_incremental()
    third_count = count_rows()

    results = pd.DataFrame({
        "stage": ["initial_load", "new_batch", "repeat"],
        "loaded_rows": [first_loaded, new_loaded, repeat_loaded],
        "warehouse_rows": [first_count, second_count, third_count],
        "expected_loaded": [len(initial), len(incoming), 0],
        "expected_total": [len(initial), len(raw), len(raw)]})

    results["passed"] = (
        (results["loaded_rows"] == results["expected_loaded"])
        & (results["warehouse_rows"] == results["expected_total"]))

    print("\nTest results:")
    print(results.to_string(index=False))

    results.to_csv(
        quality / "standalone_incremental_test.csv",
        index=False)

    if not results["passed"].all():
        raise RuntimeError("Incremental test failed")

    print("\nIncremental test passed")


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
