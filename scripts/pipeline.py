
import os
import io
import json
import time
import uuid
import zipfile
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
import matplotlib.pyplot as plt

from sqlalchemy import create_engine, text, MetaData, Table
from sqlalchemy.dialects.postgresql import insert

project = Path(
    os.environ.get(
        "BIKE_PROJECT_DIR",
        str(Path(__file__).resolve().parents[1])
    )
)

bronze = project / "data" / "bronze"
silver = project / "data" / "silver"
gold = project / "data" / "gold"
quality = project / "data" / "quality"
sql_folder = project / "sql"
analytics = project / "analytics"
logs_folder = project / "logs"

for folder in [
    bronze, silver, gold, quality,
    sql_folder, analytics, logs_folder
]:
    folder.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg2:///bike_weather"
    )
)


def load_table(connection, table_name, data, key):
    table = Table(
        table_name,
        MetaData(),
        autoload_with=connection)

    statement = insert(table)
    statement = statement.on_conflict_do_update(
        index_elements=[key],
        set_={
            column.name: statement.excluded[column.name]
            for column in table.columns
            if column.name != key})

    connection.execute(statement, data.to_dict(orient="records"))

def run_task(run_id, task_name, function, *args):
    started_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    status = "SUCCESS"
    error = ""

    try:
        result = function(*args)
        return result

    except Exception as exc:
        status = "FAILED"
        error = str(exc)
        raise

    finally:
        duration = round(time.perf_counter() - start, 3)

        log_row = pd.DataFrame([{
            "run_id": run_id,
            "task": task_name,
            "started_at": started_at,
            "status": status,
            "duration_seconds": duration,
            "error": error}])

        log_file = logs_folder / "pipeline_runs.csv"
        log_row.to_csv(
            log_file,
            mode="a",
            header=not log_file.exists(),
            index=False)
        print(f"{task_name}: {status} | {duration} seconds")

def ingest_bikes():
    file_path = bronze / "hour.csv"
    if not file_path.exists():
        url = (
            "https://archive.ics.uci.edu/static/public/"
            "275/bike+sharing+dataset.zip")

        response = requests.get(url, timeout=120)
        response.raise_for_status()

        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            file_path.write_bytes(archive.read("hour.csv"))

    data = pd.read_csv(file_path)
    print("Bike source rows:", len(data))
    return data

def ingest_weather():
    file_path = bronze / "weather.json"

    if not file_path.exists():
        params = {
            "latitude": 38.9072,
            "longitude": -77.0369,
            "start_date": "2011-01-01",
            "end_date": "2012-12-31",
            "hourly": "temperature_2m,precipitation,wind_speed_10m",
            "timezone": "America/New_York"}

        response = requests.get(
            "https://archive-api.open-meteo.com/v1/archive",
            params=params,
            timeout=120)
        response.raise_for_status()
        payload = response.json()

        if "hourly" not in payload:
            raise ValueError(payload)

        file_path.write_bytes(response.content)
    payload = json.loads(file_path.read_text(encoding="utf-8"))
    data = pd.DataFrame(payload["hourly"])
    print("Weather source rows:", len(data))
    return data

def clean_bikes(data):
    data = data.copy()
    data["dteday"] = pd.to_datetime(
        data["dteday"], errors="coerce")

    numeric_columns = data.columns.drop("dteday")
    data[numeric_columns] = data[numeric_columns].apply(
        pd.to_numeric, errors="coerce")

    data["datetime"] = (
        data["dteday"]
        + pd.to_timedelta(data["hr"], unit="h"))

    checks = pd.DataFrame(index=data.index)
    checks["valid_id"] = (
        data["instant"].notna()
        & ~data["instant"].duplicated(keep=False))

    checks["valid_datetime"] = (
        data["datetime"].notna()
        & ~data["datetime"].duplicated(keep=False))

    checks["valid_hour"] = data["hr"].between(0, 23)
    checks["nonnegative_counts"] = (
        data[["casual", "registered", "cnt"]] >= 0).all(axis=1)

    checks["correct_total"] = (
        data["cnt"] == data["casual"] + data["registered"])

    checks["valid_humidity"] = data["hum"].between(0, 1)
    passed = checks.all(axis=1)

    clean = data.loc[passed].copy()
    rejected = data.loc[~passed].copy()
    rejected["failed_rules"] = ""

    if not rejected.empty:
        rejected["failed_rules"] = checks.loc[~passed].apply(
            lambda row: ", ".join(row.index[~row]), axis=1)

    clean.to_parquet(silver / "bikes.parquet", index=False)
    rejected.to_parquet(
        quality / "bikes_quarantine.parquet", index=False)

    (~checks).sum().rename("failed_rows").to_csv(
        quality / "bikes_quality_summary.csv")

    print("Accepted bike rows:", len(clean))
    print("Rejected bike rows:", len(rejected))

    return clean, rejected

def clean_weather(data):
    data = data.copy()

    data["datetime"] = pd.to_datetime(
        data["time"], errors="coerce")

    numeric_columns = [
        "temperature_2m", "precipitation", "wind_speed_10m"]

    data[numeric_columns] = data[numeric_columns].apply(
        pd.to_numeric, errors="coerce")

    checks = pd.DataFrame(index=data.index)
    checks["valid_datetime"] = data["datetime"].notna()
    checks["unique_datetime"] = (
        ~data["datetime"].duplicated(keep=False))

    checks["valid_numbers"] = np.isfinite(
        data[numeric_columns]).all(axis=1)

    checks["nonnegative_precipitation"] = (
        data["precipitation"] >= 0)

    checks["nonnegative_wind"] = (
        data["wind_speed_10m"] >= 0)

    passed = checks.all(axis=1)
    clean = data.loc[
        passed, ["datetime"] + numeric_columns].copy()

    rejected = data.loc[~passed].copy()
    rejected["failed_rules"] = ""
    if not rejected.empty:
        rejected["failed_rules"] = checks.loc[~passed].apply(
            lambda row: ", ".join(row.index[~row]), axis=1)

    clean.to_parquet(silver / "weather.parquet", index=False)
    rejected.to_parquet(quality / "weather_quarantine.parquet", index=False)
    (~checks).sum().rename("failed_rows").to_csv(
        quality / "weather_quality_summary.csv")

    print("Accepted weather rows:", len(clean))
    print("Rejected weather rows:", len(rejected))
    return clean, rejected

def build_gold(bikes, weather):
    merged = bikes.merge(
        weather,
        on="datetime",
        how="left",
        validate="one_to_one",
        indicator=True)

    missing_weather = (merged["_merge"] == "left_only").sum()
    if missing_weather > 0:
        raise ValueError(
            f"{missing_weather} bike hours have no matching weather")

    merged = merged.drop(columns="_merge")
    merged["date_key"] = (
        merged["datetime"].dt.strftime("%Y%m%d").astype(int))
    merged["hour_key"] = merged["hr"]
    dates = merged[
        ["date_key", "dteday", "season", "mnth",
         "weekday", "holiday", "workingday"]].drop_duplicates().copy()

    dates["year"] = dates["dteday"].dt.year
    dates = dates.rename(
        columns={"dteday": "date", "mnth": "month"}).sort_values("date_key").reset_index(drop=True)

    hours = pd.DataFrame({"hour_key": range(24)})
    fact = merged[
        ["instant", "date_key", "hour_key",
         "casual", "registered", "cnt",
         "temperature_2m", "precipitation", "wind_speed_10m"]].rename(columns={"instant": "rental_id"}).copy()

    assert dates["date_key"].is_unique
    assert fact["rental_id"].is_unique
    assert not fact.duplicated(["date_key", "hour_key"]).any()
    assert fact["date_key"].isin(dates["date_key"]).all()
    assert fact["hour_key"].isin(hours["hour_key"]).all()

    merged.to_parquet(gold / "bike_weather.parquet", index=False)
    dates.to_parquet(gold / "dim_date.parquet", index=False)
    hours.to_parquet(gold / "dim_hour.parquet", index=False)
    fact.to_parquet(gold / "fact_bike_rentals.parquet", index=False)
    print("Gold fact rows:", len(fact))
    print("Hours without weather:", missing_weather)

    return dates, hours, fact

def load_warehouse(dates, hours, fact, rejected_bikes, rejected_weather):
    schema = (sql_folder / "schema.sql").read_text(encoding="utf-8")
    quarantine_schema = (
        sql_folder / "06_quarantine.sql").read_text(encoding="utf-8")

    with engine.begin() as connection:
        connection.execute(text(schema))
        connection.execute(text(quarantine_schema))
        load_table(connection, "dim_date", dates, "date_key")
        hour_target = Table(
            "dim_hour", MetaData(), autoload_with=connection)

        connection.execute(
            insert(hour_target).on_conflict_do_nothing(
                index_elements=["hour_key"]),
            hours.to_dict(orient="records"))

        if not fact.empty:
            load_table(
                connection, "fact_bike_rentals", fact, "rental_id")

        rejected_sources = {
            "bikes": rejected_bikes,
            "weather": rejected_weather}

        for source_name, rejected in rejected_sources.items():
            connection.execute(
                text("""
                    DELETE FROM quarantine
                    WHERE source_name = :source_name
                """),
                {"source_name": source_name})

            for index, row in rejected.iterrows():
                connection.execute(
                    text("""
                        INSERT INTO quarantine (
                            source_name, record_key,
                            failed_rules, row_data
                        )
                        VALUES (
                            :source_name, :record_key,
                            :failed_rules, CAST(:row_data AS JSONB)
                        )
                    """),
                    {
                        "source_name": source_name,
                        "record_key": str(index),
                        "failed_rules": row["failed_rules"],
                        "row_data": row.drop("failed_rules").to_json(
                            date_format="iso"
                        )
                    }
                )

    counts = pd.read_sql(
        """
        SELECT 'dim_date' AS table_name, COUNT(*) AS row_count
        FROM dim_date
        UNION ALL
        SELECT 'dim_hour', COUNT(*) FROM dim_hour
        UNION ALL
        SELECT 'fact_bike_rentals', COUNT(*) FROM fact_bike_rentals
        UNION ALL
        SELECT 'quarantine', COUNT(*) FROM quarantine
        ORDER BY table_name
        """,
        engine)

    print("Warehouse loading completed")
    return counts

def run_pipeline():
    run_id = uuid.uuid4().hex
    print("Run ID:", run_id)

    raw_bikes = run_task(
        run_id, "ingest_bikes", ingest_bikes)

    raw_weather = run_task(
        run_id, "ingest_weather", ingest_weather)

    clean_bike_data, rejected_bikes = run_task(
        run_id, "clean_bikes", clean_bikes, raw_bikes)

    clean_weather_data, rejected_weather = run_task(
        run_id, "clean_weather", clean_weather, raw_weather)

    dates, hours, fact = run_task(
        run_id, "build_gold", build_gold,
        clean_bike_data, clean_weather_data)

    counts = run_task(
        run_id, "load_warehouse", load_warehouse,
        dates, hours, fact, rejected_bikes, rejected_weather)

    warehouse_rows = int(
        counts.loc[
            counts["table_name"] == "fact_bike_rentals",
            "row_count"
        ].iloc[0])

    stage_counts = pd.DataFrame([
        {
            "source": "bikes",
            "bronze_rows": len(raw_bikes),
            "silver_rows": len(clean_bike_data),
            "quarantined_rows": len(rejected_bikes)
        },
        {
            "source": "weather",
            "bronze_rows": len(raw_weather),
            "silver_rows": len(clean_weather_data),
            "quarantined_rows": len(rejected_weather)
        }
    ])

    stage_counts.to_csv(
        quality / f"stage_counts_{run_id}.csv", index=False)

    counts.to_csv(
        quality / f"warehouse_counts_{run_id}.csv", index=False)

    print("Source counts:")
    print(stage_counts)
    print("Gold fact rows:", len(fact))
    print("Warehouse fact rows:", warehouse_rows)
    print("Warehouse tables:")
    print(counts)
    print("Task log:")
    logs = pd.read_csv(logs_folder / "pipeline_runs.csv")
    print(logs[logs["run_id"] == run_id])

    return run_id, counts

def run_analytics():
    analyses = [("01_busiest_hours.sql",
         "busiest_hours", "Top 5 Hours by Average Rentals"),
        ("02_working_vs_nonworking.sql",
         "working_vs_nonworking", "Working vs Non-working Days"),
        ("03_rainy_vs_dry.sql",
         "rainy_vs_dry", "Wet vs Dry Hours"),
        ("04_temperature_ranges.sql",
         "temperature_ranges", "Rentals by Temperature Range")]

    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    colors = ["steelblue", "teal", "slateblue", "darkorange"]

    try:
        for ax, item, color in zip(axes.flat, analyses, colors):
            sql_file, output_name, title = item
            query = (sql_folder / sql_file).read_text(
                encoding="utf-8")

            result = pd.read_sql(query, engine)
            result = result.replace({"Rainy": "Wet"})
            result.to_csv(analytics / f"{output_name}.csv", index=False)

            ax.bar(
                result.iloc[:, 0].astype(str),
                result.iloc[:, -1],
                color=color)

            ax.set_title(title)
            ax.set_ylabel("Average hourly rentals")
            ax.tick_params(axis="x", labelrotation=15)

        plt.tight_layout()
        fig.savefig(
            analytics / "business_questions_charts.png",
            dpi=200,
            bbox_inches="tight")

        plt.show()

    finally:
        plt.close(fig)

    print("Four SQL analyses and charts saved")

def run_complete_pipeline():
    run_id, counts = run_pipeline()
    run_task(run_id, "analytics", run_analytics)
    return run_id, counts


if __name__ == "__main__":
    run_complete_pipeline()
