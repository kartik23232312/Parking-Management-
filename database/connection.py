"""
ParkSmart — Database Connection Manager
======================================
Robust SQLite connection provider with WAL mode, foreign key enforcement,
automatic rollback on error, and thread safety.
"""

import sqlite3
import contextlib
import time
from typing import Generator
from config.settings import DATABASE_PATH, DATABASE_TIMEOUT
from utils.exceptions import DatabaseError
from utils.logger import log_error, log_info


def get_connection(db_path: str = None) -> sqlite3.Connection:
    """
    Creates and configures an SQLite database connection.
    Enforces foreign keys, enables WAL mode, and uses sqlite3.Row.
    """
    path = db_path or DATABASE_PATH
    try:
        conn = sqlite3.connect(
            path,
            timeout=DATABASE_TIMEOUT,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
        )
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {int(DATABASE_TIMEOUT * 1000)};")

        # Enforce foreign key constraints
        conn.execute("PRAGMA foreign_keys = ON;")

        # Enable Write-Ahead Logging for better concurrency (only on file databases)
        if path != ":memory:":
            for attempt in range(6):
                try:
                    mode_row = conn.execute("PRAGMA journal_mode;").fetchone()
                    if not mode_row or str(mode_row[0]).lower() != "wal":
                        conn.execute("PRAGMA journal_mode = WAL;")
                    break
                except sqlite3.OperationalError as lock_err:
                    if "locked" in str(lock_err).lower() and attempt < 5:
                        time.sleep(0.05 * (attempt + 1))
                        continue
                    raise
            conn.execute("PRAGMA synchronous = NORMAL;")

        return conn
    except sqlite3.Error as e:
        log_error("database.connection", "get_connection", f"Failed to connect to database at {path}", e)
        raise DatabaseError(f"Database connection error: {str(e)}", original_error=e)


@contextlib.contextmanager
def get_db_cursor(db_path: str = None) -> Generator[sqlite3.Cursor, None, None]:
    """
    Context manager that yields a cursor within an active transaction.
    Automatically commits on normal exit and rolls back on error.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit()
    except Exception as e:
        conn.rollback()
        log_error("database.connection", "get_db_cursor", "Transaction failed and rolled back.", e)
        raise
    finally:
        cursor.close()
        conn.close()


def test_connection(db_path: str = None) -> bool:
    """Tests if database connection and PRAGMA configurations are working."""
    try:
        with get_db_cursor(db_path) as cur:
            cur.execute("PRAGMA foreign_keys;")
            fk_status = cur.fetchone()[0]
            return fk_status == 1
    except Exception as e:
        log_error("database.connection", "test_connection", "Database test failed.", e)
        return False

