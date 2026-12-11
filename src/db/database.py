"""
database.py
Database connection management, schema migrations, and spatial helpers for RailENSO Intelligence.
Uses SQLite out of the box (data/railenso.db) while maintaining PostgreSQL/PostGIS migration parity.
"""

import math
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, Iterable, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "railenso.db")
DB_PATH = os.environ.get("RAILENSO_DB_PATH", DEFAULT_DB_PATH)
MIGRATIONS_DIR = os.path.join(BASE_DIR, "migrations")


def validate_india_coordinates(lat: float, lon: float) -> Tuple[float, float]:
    """Validates latitude/longitude within India geographical bounding box."""
    lat_f = float(lat)
    lon_f = float(lon)
    if not (6.0 <= lat_f <= 38.0 and 68.0 <= lon_f <= 98.0):
        raise ValueError(f"Coordinates ({lat_f}, {lon_f}) outside valid India bounding box.")
    return round(lat_f, 5), round(lon_f, 5)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Computes great-circle distance in kilometers between two WGS84 coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 2)


class DatabaseManager:
    """Thread-safe SQLite database manager with migration and provenance support."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.database_url = os.environ.get("DATABASE_URL", "")

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def run_migrations(self) -> List[str]:
        """Applies pending SQLite migrations from migrations/ directory."""
        applied: List[str] = []
        sqlite_migration = os.path.join(MIGRATIONS_DIR, "001_sqlite_schema.sql")
        if not os.path.exists(sqlite_migration):
            raise FileNotFoundError(f"Migration file not found: {sqlite_migration}")

        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            existing = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            if "001_sqlite_schema" not in existing:
                with open(sqlite_migration, "r", encoding="utf-8") as f:
                    sql_script = f.read()
                conn.executescript(sql_script)
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations (version, description) VALUES (?, ?)",
                    ("001_sqlite_schema", "Initial 17-table coal supply chain & climate schema"),
                )
                applied.append("001_sqlite_schema")
        with self.connect() as conn:
            if not conn.execute("SELECT 1 FROM schema_migrations WHERE version='002_climate_sources'").fetchone():
                with open(os.path.join(MIGRATIONS_DIR, '002_climate_sources.sql'), encoding='utf-8') as f:
                    conn.executescript(f.read())
                conn.execute("INSERT INTO schema_migrations(version,description) VALUES (?,?)", ('002_climate_sources','Dated official climate sources and imported observations'))
                applied.append('002_climate_sources')
        return applied

    def query_all(self, sql: str, params: Iterable[Any] = ()) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def query_one(self, sql: str, params: Iterable[Any] = ()) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(sql, tuple(params)).fetchone()
            return dict(row) if row is not None else None

    def execute(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.connect() as conn:
            cur = conn.execute(sql, tuple(params))
            return cur.rowcount

    def executemany(self, sql: str, seq_of_params: List[Tuple[Any, ...]]) -> int:
        with self.connect() as conn:
            cur = conn.executemany(sql, seq_of_params)
            return cur.rowcount

    def status(self) -> Dict[str, Any]:
        """Returns database health, backend engine, migrations, and table row counts."""
        try:
            with self.connect() as conn:
                migrations = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT version, description, applied_at FROM schema_migrations ORDER BY applied_at"
                    ).fetchall()
                ]
                tables = [
                    r["name"]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                    ).fetchall()
                ]
                counts = {}
                for tbl in tables:
                    counts[tbl] = conn.execute(f"SELECT COUNT(*) AS c FROM {tbl}").fetchone()["c"]
            return {
                "connected": True,
                "engine": "SQLite (PostGIS-compatible schema)",
                "db_path": os.path.basename(self.db_path),
                "postgis_migration_ready": os.path.exists(
                    os.path.join(MIGRATIONS_DIR, "001_postgres_postgis_schema.sql")
                ),
                "migrations": migrations,
                "table_counts": counts,
            }
        except Exception as exc:
            return {
                "connected": False,
                "engine": "SQLite",
                "error": str(exc),
                "table_counts": {},
            }


_DB_INSTANCE: Optional[DatabaseManager] = None


def get_db() -> DatabaseManager:
    global _DB_INSTANCE
    if _DB_INSTANCE is None:
        _DB_INSTANCE = DatabaseManager()
    return _DB_INSTANCE
