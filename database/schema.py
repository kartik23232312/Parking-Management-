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
    GRACE_PERIOD_MINUTES,
    MINIMUM_PARKING_FEE,
    SLOT_ID_PREFIX,
    SLOT_CATEGORIES,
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

-- 4. Parking Slots
CREATE TABLE IF NOT EXISTS parking_slots (
    slot_id TEXT PRIMARY KEY,
    slot_number INTEGER UNIQUE NOT NULL,
    category TEXT NOT NULL DEFAULT 'Standard' CHECK(category IN ('Standard', 'Premium', 'VIP', 'Disabled/EV')),
    base_hourly_rate REAL NOT NULL CHECK(base_hourly_rate >= 0.0),
    status TEXT NOT NULL DEFAULT 'Available' CHECK(status IN ('Available', 'Occupied', 'Reserved', 'Maintenance')),
    is_enabled INTEGER NOT NULL DEFAULT 1 CHECK(is_enabled IN (0, 1)),
    updated_at TEXT NOT NULL
);

-- 5. Vehicle Pricing Policies
CREATE TABLE IF NOT EXISTS pricing_policies (
    policy_id INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_name TEXT NOT NULL,
    vehicle_type TEXT UNIQUE NOT NULL,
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
    Executes within an existing connection.
    """
    cursor = conn.cursor()
    try:
        # Create tables and indexes
        cursor.executescript(SCHEMA_SQL)
        
        # Check current schema version
        cursor.execute("SELECT MAX(version) FROM schema_version;")
        row = cursor.fetchone()
        version = row[0] if row and row[0] is not None else 0

        if version < CURRENT_SCHEMA_VERSION:
            _seed_initial_data(cursor)
            cursor.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (?, ?);",
                (CURRENT_SCHEMA_VERSION, now_iso())
            )
            conn.commit()
            log_info("database.schema", "initialize_database", f"Schema initialized to v{CURRENT_SCHEMA_VERSION}")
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
        ("pricing_mode", "slot_and_type", "Pricing calculation rule mode")
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO system_settings (setting_key, setting_value, description, updated_at) VALUES (?, ?, ?, ?);",
        [(k, v, d, now) for k, v, d in settings]
    )

    # 3. Seed Vehicle Pricing Multipliers
    for vtype, mult in VEHICLE_TYPES.items():
        cursor.execute(
            """INSERT OR IGNORE INTO pricing_policies (policy_name, vehicle_type, multiplier, is_active)
               VALUES (?, ?, ?, 1);""",
            (f"{vtype} Standard Policy", vtype, mult)
        )

    # 4. Seed Initial Parking Slots (P001 to P020)
    cursor.execute("SELECT COUNT(*) FROM parking_slots;")
    slot_count = cursor.fetchone()[0]
    if slot_count == 0:
        slots_data = []
        for i in range(1, DEFAULT_CAPACITY + 1):
            slot_id = f"{SLOT_ID_PREFIX}{i:03d}"
            
            # Tier categorization
            if i <= 14:
                category = "Standard"
                rate = SLOT_CATEGORIES["Standard"]
            elif i <= 18:
                category = "Premium"
                rate = SLOT_CATEGORIES["Premium"]
            else:
                category = "VIP"
                rate = SLOT_CATEGORIES["VIP"]
                
            slots_data.append((slot_id, i, category, rate, "Available", 1, now))

        cursor.executemany(
            """INSERT INTO parking_slots 
               (slot_id, slot_number, category, base_hourly_rate, status, is_enabled, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?);""",
            slots_data
        )

