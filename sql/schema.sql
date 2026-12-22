
CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,
    date DATE NOT NULL UNIQUE,
    season INTEGER CHECK (season BETWEEN 1 AND 4),
    month INTEGER CHECK (month BETWEEN 1 AND 12),
    weekday INTEGER CHECK (weekday BETWEEN 0 AND 6),
    holiday INTEGER CHECK (holiday IN (0, 1)),
    workingday INTEGER CHECK (workingday IN (0, 1)),
    year INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_hour (
    hour_key INTEGER PRIMARY KEY
        CHECK (hour_key BETWEEN 0 AND 23)
);

CREATE TABLE IF NOT EXISTS fact_bike_rentals (
    rental_id INTEGER PRIMARY KEY,
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    hour_key INTEGER NOT NULL REFERENCES dim_hour(hour_key),
    casual INTEGER NOT NULL CHECK (casual >= 0),
    registered INTEGER NOT NULL CHECK (registered >= 0),
    cnt INTEGER NOT NULL CHECK (cnt >= 0),
    temperature_2m DOUBLE PRECISION NOT NULL,
    precipitation DOUBLE PRECISION NOT NULL CHECK (precipitation >= 0),
    wind_speed_10m DOUBLE PRECISION NOT NULL CHECK (wind_speed_10m >= 0),
    UNIQUE (date_key, hour_key),
    CHECK (cnt = casual + registered));
