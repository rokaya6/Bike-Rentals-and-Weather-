
CREATE TABLE IF NOT EXISTS quarantine (
    source_name TEXT NOT NULL,
    record_key TEXT NOT NULL,
    failed_rules TEXT NOT NULL,
    row_data JSONB NOT NULL,
    PRIMARY KEY (source_name, record_key)
);
