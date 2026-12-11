CREATE TABLE IF NOT EXISTS climate_snapshots (
    snapshot_date TEXT PRIMARY KEY,
    issued_date TEXT NOT NULL,
    enso_phase TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    imported_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS climate_index_values (
    metric TEXT NOT NULL,
    period TEXT NOT NULL,
    value REAL NOT NULL,
    units TEXT NOT NULL,
    aggregation TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    PRIMARY KEY(metric, period)
);
