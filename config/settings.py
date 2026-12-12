"""
ParkSmart — Settings Configuration
==================================
Centralized application settings, paths, billing defaults, and constants.
Follows TQM Quality Goal Q09 (Reduce Bugs) by enforcing explicit constants
and eliminating hardcoded magic values across the application.
"""

from pathlib import Path
import os

# Base Directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
BACKUP_DIR = BASE_DIR / "backups"
EXPORT_DIR = BASE_DIR / "exports"
DOCS_DIR = BASE_DIR / "docs"

# Ensure runtime directories exist
for directory in [DATA_DIR, LOG_DIR, BACKUP_DIR, EXPORT_DIR]:
    os.makedirs(directory, exist_ok=True)

# Database Settings
DATABASE_PATH = os.environ.get("PARKSMART_DB_PATH", str(DATA_DIR / "parksmart.db"))
os.makedirs(Path(DATABASE_PATH).resolve().parent, exist_ok=True)
DATABASE_TIMEOUT = 15.0  # seconds to wait before SQLite busy timeout

# Application Metadata
APP_NAME = "ParkSmart"
APP_SUBTITLE = "Smart Parking Management System"
APP_VERSION = "1.0.0"
QUALITY_GOAL = "TQM Q09 — Reduce Bugs"
AUTHOR = "ParkSmart Engineering Team (BBAT104)"

# Default Parking & Capacity Rules
DEFAULT_CAPACITY = 20
MIN_CAPACITY = 1
MAX_CAPACITY = 500
SLOT_ID_PREFIX = "P"

# Default Billing Rules
CURRENCY_SYMBOL = "₹"
DEFAULT_HOURLY_RATE = 30.00
MINIMUM_PARKING_FEE = 20.00
GRACE_PERIOD_MINUTES = 15  # Free exit if under grace period
BILLING_INTERVAL_MINUTES = 60  # Per-hour billing increment

# Uniform Parking Slot Category (no Premium/VIP/Standard tiers; price is by vehicle type)
DEFAULT_SLOT_CATEGORY = "General"
SLOT_CATEGORIES = {
    "General": DEFAULT_HOURLY_RATE,
}

# Supported Vehicle Types and Hourly Rates / Multipliers
VEHICLE_HOURLY_RATES = {
    "Car": 30.00,
    "Bike": 15.00,
    "Scooter": 15.00,
    "Other": 45.00,
}

VEHICLE_TYPES = {
    "Car": 1.0,
    "Bike": 0.5,
    "Scooter": 0.5,
    "Other": 1.5
}

# Slot Statuses
SLOT_STATUS_AVAILABLE = "Available"
SLOT_STATUS_OCCUPIED = "Occupied"
SLOT_STATUS_RESERVED = "Reserved"
SLOT_STATUS_MAINTENANCE = "Maintenance"

# Roles
ROLE_ADMIN = "Admin"
ROLE_ATTENDANT = "Attendant"

# Logging Settings
LOG_FILE_PATH = str(LOG_DIR / "parksmart.log")
LOG_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per file
LOG_BACKUP_COUNT = 5             # Keep 5 rotating backups

