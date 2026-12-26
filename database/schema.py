"""
ParkSmart — Database Schema Definition & Initializer
===================================================
Normalized SQLite DDL schemas, constraints, indexes, and initial seeds.
Complies with TQM Q09 (Reduce Bugs) via strict type checks, foreign keys,
and uniqueness constraints.
"""

import sqlite3
from config.settings import (
    DEFAULT_CAPACITY,
    DEFAULT_HOURLY_RATE,
    DEFAULT_SLOT_CATEGORY,
    GRACE_PERIOD_MINUTES,
    MINIMUM_PARKING_FEE,
    SLOT_ID_PREFIX,
    SLOT_CATEGORIES,
    VEHICLE_HOURLY_RATES,
    VEHICLE_TYPES
)
from utils.helpers import now_iso
from utils.logger import log_info, log_error

CURRENT_SCHEMA_VERSION = 1

SCHEMA_SQL = """
-- 1. Schema Version Tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

-- 2. User Roles
CREATE TABLE IF NOT EXISTS roles (
    role_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name TEXT UNIQUE NOT NULL,
    description TEXT
);

-- 3. Users Table
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(role_id) ON DELETE RESTRICT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 4. Building Floors (Multi-Floor Parking Support)
CREATE TABLE IF NOT EXISTS floors (
    floor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    floor_code TEXT UNIQUE NOT NULL,
    floor_name TEXT UNIQUE NOT NULL,
    floor_number INTEGER UNIQUE NOT NULL,
    description TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TEXT NOT NULL
);

-- 5. Parking Slots (Uniform parking bays across floors)
CREATE TABLE IF NOT EXISTS parking_slots (
    slot_id TEXT PRIMARY KEY,
    slot_number INTEGER UNIQUE NOT NULL,
    floor_id INTEGER NOT NULL DEFAULT 1 REFERENCES floors(floor_id) ON DELETE RESTRICT,
    category TEXT NOT NULL DEFAULT 'General' CHECK(category IN ('General', 'Standard')),
    base_hourly_rate REAL NOT NULL CHECK(base_hourly_rate >= 0.0),
    status TEXT NOT NULL DEFAULT 'Available' CHECK(status IN ('Available', 'Occupied', 'Reserved', 'Maintenance')),
    is_enabled INTEGER NOT NULL DEFAULT 1 CHECK(is_enabled IN (0, 1)),
    updated_at TEXT NOT NULL
);

-- 6. Vehicle Pricing Policies (Price based on Vehicle Type)
CREATE TABLE IF NOT EXISTS pricing_policies (
    policy_id INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_name TEXT NOT NULL,
    vehicle_type TEXT UNIQUE NOT NULL,
    hourly_rate REAL NOT NULL DEFAULT 30.0 CHECK(hourly_rate >= 0.0),
    multiplier REAL NOT NULL DEFAULT 1.0 CHECK(multiplier >= 0.0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1))
);

-- 6. Parking Records (Entry, Exit & Billing Snapshots)
CREATE TABLE IF NOT EXISTS parking_records (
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
);

-- 7. Slot Pricing Audit History
CREATE TABLE IF NOT EXISTS slot_pricing_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_id TEXT NOT NULL REFERENCES parking_slots(slot_id) ON DELETE RESTRICT,
    old_rate REAL NOT NULL CHECK(old_rate >= 0.0),
    new_rate REAL NOT NULL CHECK(new_rate >= 0.0),
    changed_by_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    changed_at TEXT NOT NULL,
    reason TEXT
);

-- 8. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    username TEXT NOT NULL,
    action TEXT NOT NULL,
    module TEXT NOT NULL,
    details TEXT NOT NULL,
    ip_or_host TEXT
);

-- 9. Q09 Bug Reports
CREATE TABLE IF NOT EXISTS bug_reports (
    bug_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    steps_to_reproduce TEXT,
    expected_result TEXT,
    actual_result TEXT,
    severity TEXT NOT NULL CHECK(severity IN ('Low', 'Medium', 'High', 'Critical')),
    priority TEXT NOT NULL CHECK(priority IN ('Low', 'Medium', 'High', 'Urgent')),
    reported_by_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    assigned_to_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open', 'In Progress', 'Resolved', 'Closed', 'Reopened')),
    resolution_notes TEXT,
    reported_at TEXT NOT NULL,
    resolved_at TEXT
);

-- 10. System Settings
CREATE TABLE IF NOT EXISTS system_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    description TEXT,
    updated_at TEXT NOT NULL
);

-- Performance & Integrity Indexes
CREATE INDEX IF NOT EXISTS idx_records_vehicle ON parking_records(vehicle_number);
CREATE INDEX IF NOT EXISTS idx_records_slot ON parking_records(slot_id);
CREATE INDEX IF NOT EXISTS idx_records_active ON parking_records(is_active);
CREATE INDEX IF NOT EXISTS idx_records_entry ON parking_records(entry_time);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_bugs_status ON bug_reports(status);
"""


def initialize_database(conn: sqlite3.Connection):
    """
    Executes schema creation and initial data seeding if not already present.
    Thread-safe and multi-worker safe (handles concurrent Gunicorn worker boots).
    """
    cursor = conn.cursor()
    try:
        # Create tables and indexes idempotently
        cursor.executescript(SCHEMA_SQL)

        # Acquire write lock before checking version so concurrent workers don't race
        conn.execute("BEGIN IMMEDIATE;")
        cursor.execute("SELECT MAX(version) FROM schema_version;")
        row = cursor.fetchone()
        version = row[0] if row and row[0] is not None else 0

        if version < CURRENT_SCHEMA_VERSION:
            _seed_initial_data(cursor)
            cursor.execute(
                "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, ?);",
                (CURRENT_SCHEMA_VERSION, now_iso())
            )
            conn.commit()
            log_info("database.schema", "initialize_database", f"Schema initialized to v{CURRENT_SCHEMA_VERSION}")
        else:
            conn.rollback()
    except Exception as e:
        conn.rollback()
        log_error("database.schema", "initialize_database", "Database initialization failed.", e)
        raise


def _seed_initial_data(cursor: sqlite3.Cursor):
    """Populates foundational seed data: roles, system settings, vehicle policies, and initial slots."""
    now = now_iso()
    
    # 1. Seed Roles
    roles = [
        (1, "Admin", "Full administrative access and system configuration"),
        (2, "Attendant", "Vehicle entry, exit, billing, and occupancy lookup")
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO roles (role_id, role_name, description) VALUES (?, ?, ?);",
        roles
    )

    # 2. Seed System Settings
    settings = [
        ("capacity", str(DEFAULT_CAPACITY), "Total number of parking slots"),
        ("grace_period_minutes", str(GRACE_PERIOD_MINUTES), "Free parking grace period"),
        ("minimum_charge", str(MINIMUM_PARKING_FEE), "Minimum chargeable parking fee"),
        ("currency_symbol", "₹", "Display currency symbol"),
        ("theme", "dark", "Selected appearance mode: dark or light"),
        ("pricing_mode", "vehicle_type_only", "Pricing calculation based strictly on vehicle type")
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO system_settings (setting_key, setting_value, description, updated_at) VALUES (?, ?, ?, ?);",
        [(k, v, d, now) for k, v, d in settings]
    )

    # 3. Seed Vehicle Type Hourly Rates & Multipliers
    for vtype, mult in VEHICLE_TYPES.items():
        vrate = VEHICLE_HOURLY_RATES.get(vtype, round(DEFAULT_HOURLY_RATE * mult, 2))
        cursor.execute(
            """INSERT OR IGNORE INTO pricing_policies (policy_name, vehicle_type, hourly_rate, multiplier, is_active)
               VALUES (?, ?, ?, ?, 1);""",
            (f"{vtype} Vehicle Rate", vtype, vrate, mult)
        )

    # 4. Seed Initial Building Floors (Ground Floor & First Floor)
    floors_seed = [
        (1, "G", "Ground Floor (G)", 0, "Main Ground Level Parking", 1, now),
        (2, "L1", "First Floor (L1)", 1, "Upper Level Parking Bays", 1, now),
    ]
    cursor.executemany(
        """INSERT OR IGNORE INTO floors
           (floor_id, floor_code, floor_name, floor_number, description, is_active, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?);""",
        floors_seed
    )

    # 5. Seed Initial Parking Slots (P001 to P020 across Ground & First Floors, uniform bay type)
    cursor.execute("SELECT COUNT(*) FROM parking_slots;")
    slot_count = cursor.fetchone()[0]
    if slot_count == 0:
        slots_data = []
        for i in range(1, DEFAULT_CAPACITY + 1):
            slot_id = f"{SLOT_ID_PREFIX}{i:03d}"
            floor_id = 1 if i <= 10 else 2
            slots_data.append((slot_id, i, floor_id, DEFAULT_SLOT_CATEGORY, DEFAULT_HOURLY_RATE, "Available", 1, now))

        cursor.executemany(
            """INSERT OR IGNORE INTO parking_slots 
               (slot_id, slot_number, floor_id, category, base_hourly_rate, status, is_enabled, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?);""",
            slots_data
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_slots_floor ON parking_slots(floor_id);")

