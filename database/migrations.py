"""
ParkSmart — Database Migrations Manager
======================================
Handles schema version upgrades safely with automatic rollback on error.
Preserves existing data and historical records during upgrades.
"""

import sqlite3
from utils.logger import log_info, log_error
from utils.helpers import now_iso

MIGRATIONS = {}


def apply_migrations(conn: sqlite3.Connection):
    """Applies any pending database schema migrations in chronological order."""
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(version) FROM schema_version;")
    row = cursor.fetchone()
    current_version = row[0] if row and row[0] is not None else 0

    pending = sorted([v for v in MIGRATIONS.keys() if v > current_version])
    for version in pending:
        try:
            log_info("database.migrations", "apply_migrations", f"Applying migration v{version}...")
            MIGRATIONS[version](cursor)
            cursor.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (?, ?);",
                (version, now_iso())
            )
            conn.commit()
            log_info("database.migrations", "apply_migrations", f"Migration v{version} applied successfully.")
        except Exception as e:
            conn.rollback()
            log_error("database.migrations", "apply_migrations", f"Migration v{version} failed.", e)
            raise

