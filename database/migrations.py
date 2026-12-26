"""
ParkSmart — Database Migrations Manager
======================================
Handles schema version upgrades safely with automatic rollback on error.
Preserves existing data and historical records during upgrades.
"""

import sqlite3
from config.settings import DEFAULT_HOURLY_RATE, DEFAULT_SLOT_CATEGORY, VEHICLE_HOURLY_RATES
from utils.logger import log_info, log_error
from utils.helpers import now_iso


def _migrate_v2_multi_floor(cursor: sqlite3.Cursor):
    """Upgrades v1 databases to multi-floor building support cleanly."""
    now = now_iso()
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS floors (
               floor_id INTEGER PRIMARY KEY AUTOINCREMENT,
               floor_code TEXT UNIQUE NOT NULL,
               floor_name TEXT UNIQUE NOT NULL,
               floor_number INTEGER UNIQUE NOT NULL,
               description TEXT,
               is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
               created_at TEXT NOT NULL
           );"""
    )

    floors_seed = [
        (1, "G", "Ground Floor (G)", 0, "Main Ground Level Parking", 1, now),
        (2, "L1", "First Floor (L1)", 1, "Upper Level Parking Bays", 1, now),
    ]
    cursor.executemany(
        """INSERT OR IGNORE INTO floors
           (floor_id, floor_code, floor_name, floor_number, description, is_active, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?);""",
        floors_seed,
    )

    cursor.execute("PRAGMA table_info(parking_slots);")
    cols = {row[1] for row in cursor.fetchall()}
    if "floor_id" not in cols:
        cursor.execute(
            "ALTER TABLE parking_slots ADD COLUMN floor_id INTEGER REFERENCES floors(floor_id) ON DELETE RESTRICT;"
        )
        cursor.execute(
            "UPDATE parking_slots SET floor_id = CASE WHEN slot_number > 10 THEN 2 ELSE 1 END WHERE floor_id IS NULL;"
        )

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_slots_floor ON parking_slots(floor_id);")


def _migrate_v3_vehicle_only_pricing(cursor: sqlite3.Cursor):
    """Removes Premium/VIP/Standard slot tiers and migrates pricing strictly to Vehicle Type."""
    conn = cursor.connection

    # 1. Add hourly_rate column to pricing_policies if missing
    cursor.execute("PRAGMA table_info(pricing_policies);")
    pcols = {row[1] for row in cursor.fetchall()}
    if pcols and "hourly_rate" not in pcols:
        cursor.execute("ALTER TABLE pricing_policies ADD COLUMN hourly_rate REAL NOT NULL DEFAULT 30.0;")
        for vtype, vrate in VEHICLE_HOURLY_RATES.items():
            cursor.execute(
                "UPDATE pricing_policies SET hourly_rate = ? WHERE LOWER(vehicle_type) = LOWER(?);",
                (vrate, vtype),
            )

    # 2. Clean floor description & pricing_mode setting (if tables exist)
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='floors';")
    if cursor.fetchone():
        cursor.execute(
            "UPDATE floors SET description = 'Upper Level Parking Bays' WHERE floor_code = 'L1' AND description LIKE '%Premium%';"
        )
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='system_settings';")
    if cursor.fetchone():
        cursor.execute(
            "UPDATE system_settings SET setting_value = 'vehicle_type_only' WHERE setting_key = 'pricing_mode';"
        )

    # 3. Ensure parking_slots allows 'General' and unify all slots
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='parking_slots';")
    row = cursor.fetchone()
    ddl = row[0] if row else ""
    if "'General'" not in ddl:
        conn.commit()
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute("PRAGMA legacy_alter_table = ON;")
        cursor.execute("ALTER TABLE parking_slots RENAME TO parking_slots_legacy_v2;")
        cursor.execute(
            """CREATE TABLE parking_slots (
                   slot_id TEXT PRIMARY KEY,
                   slot_number INTEGER UNIQUE NOT NULL,
                   floor_id INTEGER NOT NULL DEFAULT 1 REFERENCES floors(floor_id) ON DELETE RESTRICT,
                   category TEXT NOT NULL DEFAULT 'General' CHECK(category IN ('General', 'Standard')),
                   base_hourly_rate REAL NOT NULL CHECK(base_hourly_rate >= 0.0),
                   status TEXT NOT NULL DEFAULT 'Available' CHECK(status IN ('Available', 'Occupied', 'Reserved', 'Maintenance')),
                   is_enabled INTEGER NOT NULL DEFAULT 1 CHECK(is_enabled IN (0, 1)),
                   updated_at TEXT NOT NULL
               );"""
        )
        cursor.execute(
            """INSERT INTO parking_slots
               (slot_id, slot_number, floor_id, category, base_hourly_rate, status, is_enabled, updated_at)
               SELECT slot_id, slot_number, COALESCE(floor_id, 1), ?, ?, status, is_enabled, updated_at
               FROM parking_slots_legacy_v2;""",
            (DEFAULT_SLOT_CATEGORY, DEFAULT_HOURLY_RATE),
        )
        cursor.execute("DROP TABLE parking_slots_legacy_v2;")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_slots_floor ON parking_slots(floor_id);")
        conn.commit()
        conn.execute("PRAGMA legacy_alter_table = OFF;")
        conn.execute("PRAGMA foreign_keys = ON;")
    else:
        cursor.execute(
            "UPDATE parking_slots SET category = ?, base_hourly_rate = ?;",
            (DEFAULT_SLOT_CATEGORY, DEFAULT_HOURLY_RATE),
        )


def _migrate_v4_repair_slot_fk_references(cursor: sqlite3.Cursor):
    """Repairs any child table FKs accidentally rewritten to parking_slots_legacy_v2."""
    conn = cursor.connection
    cursor.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' AND sql LIKE '%parking_slots_legacy_v2%';"
    )
    broken = {row[0]: row[1] for row in cursor.fetchall()}
    if not broken:
        return

    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF;")
    conn.execute("PRAGMA legacy_alter_table = ON;")

    if "parking_records" in broken:
        cursor.execute("ALTER TABLE parking_records RENAME TO parking_records_repair_tmp;")
        cursor.execute(
            """CREATE TABLE parking_records (
                   record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                   vehicle_number TEXT NOT NULL,
                   vehicle_type TEXT NOT NULL,
                   customer_name TEXT,
                   customer_phone TEXT,
                   slot_id TEXT NOT NULL REFERENCES parking_slots(slot_id) ON DELETE RESTRICT,
                   entry_time TEXT NOT NULL,
                   exit_time TEXT,
                   entry_by_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
                   exit_by_user_id INTEGER REFERENCES users(user_id) ON DELETE RESTRICT,
                   hourly_rate_applied REAL NOT NULL CHECK(hourly_rate_applied >= 0.0),
                   total_duration_minutes INTEGER CHECK(total_duration_minutes IS NULL OR total_duration_minutes >= 0),
                   total_amount REAL CHECK(total_amount IS NULL OR total_amount >= 0.0),
                   payment_status TEXT NOT NULL DEFAULT 'Pending' CHECK(payment_status IN ('Pending', 'Paid', 'Waived')),
                   receipt_number TEXT UNIQUE,
                   notes TEXT,
                   is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1))
               );"""
        )
        cursor.execute("INSERT INTO parking_records SELECT * FROM parking_records_repair_tmp;")
        cursor.execute("DROP TABLE parking_records_repair_tmp;")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_vehicle ON parking_records(vehicle_number);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_slot ON parking_records(slot_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_active ON parking_records(is_active);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_entry ON parking_records(entry_time);")

    if "slot_pricing_history" in broken:
        cursor.execute("ALTER TABLE slot_pricing_history RENAME TO slot_pricing_history_repair_tmp;")
        cursor.execute(
            """CREATE TABLE slot_pricing_history (
                   history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                   slot_id TEXT NOT NULL REFERENCES parking_slots(slot_id) ON DELETE RESTRICT,
                   old_rate REAL NOT NULL CHECK(old_rate >= 0.0),
                   new_rate REAL NOT NULL CHECK(new_rate >= 0.0),
                   changed_by_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
                   changed_at TEXT NOT NULL,
                   reason TEXT
               );"""
        )
        cursor.execute("INSERT INTO slot_pricing_history SELECT * FROM slot_pricing_history_repair_tmp;")
        cursor.execute("DROP TABLE slot_pricing_history_repair_tmp;")

    conn.commit()
    conn.execute("PRAGMA legacy_alter_table = OFF;")
    conn.execute("PRAGMA foreign_keys = ON;")


MIGRATIONS = {
    2: _migrate_v2_multi_floor,
    3: _migrate_v3_vehicle_only_pricing,
    4: _migrate_v4_repair_slot_fk_references,
}


def apply_migrations(conn: sqlite3.Connection):
    """Applies any pending database schema migrations in chronological order safely."""
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(version) FROM schema_version;")
    row = cursor.fetchone()
    current_version = row[0] if row and row[0] is not None else 0

    pending = sorted([v for v in MIGRATIONS.keys() if v > current_version])
    for version in pending:
        try:
            conn.execute("BEGIN IMMEDIATE;")
            cursor.execute("SELECT MAX(version) FROM schema_version;")
            live_row = cursor.fetchone()
            live_version = live_row[0] if live_row and live_row[0] is not None else 0
            if version <= live_version:
                conn.rollback()
                continue

            log_info("database.migrations", "apply_migrations", f"Applying migration v{version}...")
            MIGRATIONS[version](cursor)
            cursor.execute(
                "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, ?);",
                (version, now_iso())
            )
            conn.commit()
            log_info("database.migrations", "apply_migrations", f"Migration v{version} applied successfully.")
        except Exception as e:
            conn.rollback()
            log_error("database.migrations", "apply_migrations", f"Migration v{version} failed.", e)
            raise
