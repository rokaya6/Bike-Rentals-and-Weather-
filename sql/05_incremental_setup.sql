
CREATE SCHEMA IF NOT EXISTS incremental_demo;
CREATE TABLE IF NOT EXISTS incremental_demo.fact_bike_rentals (
    LIKE public.fact_bike_rentals INCLUDING ALL,
    FOREIGN KEY (date_key) REFERENCES public.dim_date(date_key),
    FOREIGN KEY (hour_key) REFERENCES public.dim_hour(hour_key)
);

CREATE TABLE IF NOT EXISTS incremental_demo.watermarks (
    source_name TEXT PRIMARY KEY,
    last_id INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO incremental_demo.watermarks (source_name, last_id)
VALUES ('bikes', 0)
ON CONFLICT (source_name) DO NOTHING;
