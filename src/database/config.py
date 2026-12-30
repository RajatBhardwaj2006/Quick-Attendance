import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "quickattendance.db"

_init_lock = threading.Lock()
_initialized_db: Path | None = None


def get_db_path() -> Path:
    """Return the path to the local SQLite database file."""
    override = os.getenv("QUICKATTENDANCE_DB_PATH")
    return Path(override).expanduser().resolve() if override else DEFAULT_DB_PATH


def init_db(db_path: Path | None = None) -> Path:
    """Ensure the local SQLite database file and schema exist."""
    global _initialized_db
    target = (db_path or get_db_path()).resolve()
    with _init_lock:
        if _initialized_db == target and target.exists():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn = sqlite3.connect(str(target), timeout=15.0)
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.executescript(schema_sql)
            # Safe additive migrations for existing local SQLite databases.
            existing_cols = {
                r[1] for r in conn.execute("PRAGMA table_info(subjects)").fetchall()
            }
            if "class_start_time" not in existing_cols:
                conn.execute(
                    "ALTER TABLE subjects ADD COLUMN class_start_time TEXT NOT NULL DEFAULT '09:00'"
                )
            if "class_end_time" not in existing_cols:
                conn.execute(
                    "ALTER TABLE subjects ADD COLUMN class_end_time TEXT NOT NULL DEFAULT '10:00'"
                )
            if "grace_minutes" not in existing_cols:
                conn.execute(
                    "ALTER TABLE subjects ADD COLUMN grace_minutes INTEGER NOT NULL DEFAULT 10"
                )
            conn.commit()
        finally:
            conn.close()
        _initialized_db = target
    return target


@contextmanager
def get_connection():
    """Yield a configured SQLite connection that commits on success and always closes."""
    db_path = init_db()
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
