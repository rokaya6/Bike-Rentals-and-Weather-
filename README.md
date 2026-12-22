# Bike Rentals and Weather Data Pipeline

Data Engineering Course Project
Badr University in Assiut

## Team Members

- Taghred Ayman Ahmed
- Jessy Diaa

## Project Overview

This project combines hourly bike-rental counts from UCI with
historical weather from Open-Meteo for Washington, D.C.,
from January 2011 through December 2012.

The pipeline reads two formats, CSV and JSON, checks data quality,
creates Parquet lake layers, loads a PostgreSQL star schema,
and produces SQL analysis results and charts.

## Business Questions

1. Which hours have the highest average bike rentals?
2. How do average hourly rentals differ between working and non-working days?
3. How do average hourly rentals differ between wet and dry hours?
4. How do average hourly rentals vary across temperature ranges?

## Project Layout

| Path | Purpose |
|---|---|
| scripts/setup_colab.py | Install dependencies and prepare PostgreSQL |
| scripts/pipeline.py | Run the main pipeline and analytics |
| incremental_test.py | Run the separate incremental-load demonstration |
| requirements.txt | Python packages and tested versions |
| DATA_SOURCES.md | Source links, licences and processing notes |
| sql/ | Table definitions and analysis queries |
| data/bronze/ | Original source files and incremental batches |
| data/silver/ | Clean Parquet datasets |
| data/gold/ | Joined data and prepared warehouse tables |
| data/quality/ | Quality summaries, rejected rows and test evidence |
| data/samples/ | Small CSV and JSON samples |
| analytics/ | SQL results and charts |
| logs/ | Task statuses, durations and errors |
| docs/diagrams/ | Architecture and star-schema diagrams |
| incremental_demo/ | Files used to simulate incoming bike data |

## How to Run in Google Colab

Place the complete project folder in Google Drive at:
MyDrive/Bike_Weather_DE_Project

Open a Colab notebook and mount Drive:

    from google.colab import drive
    drive.mount("/content/drive")

Run the setup script:

    import subprocess
    import sys

    project_path = "/content/drive/MyDrive/Bike_Weather_DE_Project"

    subprocess.run(
        [sys.executable, project_path + "/scripts/setup_colab.py"],
        check=True)

Run the main pipeline:

    subprocess.run(
        [sys.executable, project_path + "/scripts/pipeline.py"],
        check=True)

Run the incremental demonstration:

    subprocess.run(
        [sys.executable, project_path + "/incremental_test.py"],
        check=True
    )

The initial setup and missing source downloads need internet access.
After a Colab runtime is deleted, mount Drive and run setup again.
The PostgreSQL database is temporary; project files remain on Drive.

## Main Pipeline Tasks

1. Read bike CSV; download it if absent.
2. Read weather JSON; request it from the API if absent.
3. Convert and validate bike data, saving accepted and rejected rows.
4. Convert and validate weather data.
5. Join by date-hour and prepare Gold tables.
6. Upsert dimensions and facts into PostgreSQL and refresh quarantine.
7. Execute four SQL analyses and save charts.

Existing Bronze files are reused. They are not automatically refreshed.
A failed task stops subsequent tasks and is recorded in the run log.

## Warehouse Design

- Fact: fact_bike_rentals
- Dimensions: dim_date and dim_hour
- Grain: one row per recorded date and hour in Washington, D.C.
- Primary fact key: rental_id
- Unique fact combination: date_key and hour_key

See docs/diagrams/star_schema.png.

## Data Quality

Bike checks cover IDs, date-hours, hour range, nonnegative counts,
the total-count equation and normalized humidity.

Weather checks cover timestamps, duplicates, finite numeric values,
nonnegative precipitation and nonnegative wind speed.

Rejected rows and reasons are saved in files and the PostgreSQL
quarantine table. Missing weather matches stop the Gold task.

## Incremental Demonstration

This is a separate test using historical data to simulate arrivals.
It uses instant as an increasing-ID watermark.

Every execution resets only the incremental_demo fact table and its
bike watermark, then performs these stages:

| Stage | Newly loaded rows | Total test fact rows |
|---|---:|---:|
| Initial load | 17355 | 17355 |
| Add the final day's records | 24 | 17379 |
| Repeat without new records | 0 | 17379 |

The public warehouse tables are retained.
Loading and watermark updates share one database transaction.
This strategy assumes increasing IDs and does not detect changes
to older records.

## Validation and Outputs

Observed warehouse counts:

- dim_date: 731
- dim_hour: 24
- fact_bike_rentals: 17379
- quarantine: 0

Evidence includes:

- data/quality/pipeline_repeat_test.csv
- data/quality/standalone_incremental_test.csv
- data/quality/bikes_quality_summary.csv
- data/quality/weather_quality_summary.csv
- logs/pipeline_runs.csv

Re-running the main pipeline was tested without increasing table counts.
The main chart is analytics/business_questions_charts.png.

## Configuration

Scripts accept BIKE_PROJECT_DIR to override the project directory.
Pipeline and incremental scripts accept DATABASE_URL.
The default connection uses the local bike_weather PostgreSQL database.
The setup script is specifically intended for a standard Colab runtime.

## Data Attribution and Limitations

Bike data: Hadi Fanaee-T, UCI Bike Sharing dataset.
https://doi.org/10.24432/C5W894

Weather data by Open-Meteo.com:
https://open-meteo.com/

Both datasets use CC BY 4.0.
See DATA_SOURCES.md for links, attribution and modifications.

Weather represents a city location, not individual rental stations.
Wet means precipitation greater than zero, including rain or snow.
Bike date-hour labels are treated as local time for joining.
The analyses describe associations, not causal effects.
