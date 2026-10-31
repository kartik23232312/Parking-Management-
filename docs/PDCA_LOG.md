# Deming PDCA (Plan-Do-Check-Act) Quality Improvement Log
## ParkSmart — TQM Quality Goal Q09: Reduce Bugs
**Course:** BBAT104 | **Methodology:** Deming Continuous Quality Improvement Cycle

---

## Cycle 1: Database Integrity & Relational Constraint Enforcement

### 1. Plan
- **Problem Statement**: In parking applications, orphaned vehicle records and inconsistent slot availability occur if slots are deleted or assigned concurrently.
- **Objective**: Ensure that 100% of database operations maintain ACID compliance and foreign key integrity.
- **Success Criteria**: Zero orphaned records; foreign key violations intercepted in automated tests.

### 2. Do
- Implemented normalized SQLite schema in `database/schema.py` with `PRAGMA foreign_keys = ON;`.
- Configured `ON DELETE RESTRICT` for users and parking slots.
- Created `database/connection.py` context manager with automatic rollback on unhandled exceptions and WAL mode.

### 3. Check
- Executed `tests/test_database.py`.
- **Finding**: During capacity reduction testing, test fixtures passed `admin_user_id=1` without pre-seeding the user, triggering `sqlite3.IntegrityError: FOREIGN KEY constraint failed`.
- **Evaluation**: The foreign key constraint proved 100% functional, preventing orphaned audit records.

### 4. Act
- Updated test fixtures to create parent records in `setUp()`.
- Standardized all repository methods to use parameterized queries (`?`), eliminating SQL injection risk.

---

## Cycle 2: Financial Precision & Fee Calculation

### 1. Plan
- **Problem Statement**: Standard binary floating-point numbers (`float`) introduce rounding inaccuracies (e.g., ₹30.00000004) when multiplying hourly tariffs and vehicle type fractions.
- **Objective**: Guarantee zero currency rounding discrepancies on customer invoices and financial audit reports.
- **Success Criteria**: All monetary values computed to exact 2-decimal precision.

### 2. Do
- Refactored `services/pricing_service.py` to use Python standard-library `decimal.Decimal`.
- Applied explicit `quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` to all tariff calculations.
- Integrated free grace period rule ($\le 15$ mins = ₹0.00) and minimum fee enforcement.

### 3. Check
- Executed `tests/test_pricing.py` across 7 test cases covering 10m grace period, 16m 1-hour billing, 65m 2-hour billing, 0.5x bike multipliers, and minimum charge boundary conditions.
- **Finding**: All 7 tests passed with 0.00 ₹ variance from expected financial totals.

### 4. Act
- Institutionalized Decimal arithmetic across reporting services (`services/report_service.py`) and thermal receipt generation.

---

## Cycle 3: Dynamic Slot Capacity & Decommissioning Safety

### 1. Plan
- **Problem Statement**: Standard parking software fixes capacity at a hardcoded number (e.g., 20). If administrators attempt to reduce capacity while vehicles are parked, data loss occurs.
- **Objective**: Allow dynamic expansion and safe contraction without ever deleting occupied slots or losing historical receipts.
- **Success Criteria**: Capacity reduction blocked if candidate slots are occupied; past records retained.

### 2. Do
- Created `services/capacity_service.py`.
- Expansion: Dynamically inserts sequential slots (`P021`, `P022`).
- Contraction:
  1. Verifies that no target slot has `status != 'Available'`.
  2. Verifies that no target slot has active unexited parking sessions.
  3. If past records exist, marks slot as disabled (`is_enabled=0`, `status='Maintenance'`) rather than deleting it.

### 3. Check
- Executed `tests/test_capacity.py` (6 automated test cases).
- **Finding**: Marking `P020` as occupied and attempting to shrink capacity from 20 to 18 immediately raised `CapacityError`, successfully preventing data loss.
- **Finding**: Decommissioning a slot with past completed records preserved the slot row with `is_enabled=0`, leaving historical receipts intact.

### 4. Act
- Standardized the slot retirement pattern across the entire system.
- Connected real-time dashboard notifications to capacity changes.

---

## Cycle 4: Defect Tracking & Regression Automation (TQM Q09)

### 1. Plan
- **Problem Statement**: Discovered defects are often forgotten or repeated if not tracked in an audit repository.
- **Objective**: Build an internal bug tracker and automated regression test suite to achieve Zero Defects on release.
- **Success Criteria**: Dedicated SQLite defect tracker and 100% passing test suite.

### 2. Do
- Implemented `services/bug_service.py` and `ui/bug_tracker_view.py`.
- Developed automated test suites across all 11 modules (`tests/`).
- Enforced rotating diagnostic logging with password redaction (`utils/logger.py`).

### 3. Check
- Executed `python -m unittest discover tests`.
- **Finding**: All 63 automated unit tests passed in 3.849 seconds with 0 errors and 0 failures.

### 4. Act
- Packaged complete TQM documentation, user manuals, and Pareto analysis into `docs/`.
- Ready for official production release.

