# ParkSmart — Smart Parking Management System
### Total Quality Management (TQM) Project — BBAT104
**Assigned Quality Goal:** **Q09 — Reduce Bugs**  
**Engineering Methodology:** Poka-Yoke (Mistake-Proofing), Zero Defects, Layered Architecture, Automated Regression Testing  
**Technology Stack:** Python 3 (Tkinter / CustomTkinter), SQLite (WAL Mode, Parameterized Queries, ACID Transactions), Decimal Financial Arithmetic  
**Target Platform:** Windows 10 & Windows 11 (AMD64)  

---

## 🅿️ Project Overview

**ParkSmart** is an enterprise-grade desktop parking management application engineered from the ground up to eliminate operational and software bugs. Built for commercial parking lots, corporate garages, and municipal facilities, it delivers real-time occupancy monitoring, dynamic slot capacity expansion/contraction, individual slot pricing, automated checkout billing with thermal receipts, employee account management, and a dedicated software defect tracker conforming to **TQM Quality Goal Q09 (Reduce Bugs)**.

```
┌──────────────────────────────────────────────────────────┐
│                   PARKSMART DASHBOARD                    │
├─────────────────┬────────────────────────────────────────┤
│  📊 Dashboard   │  TOTAL SLOTS: 20   AVAILABLE: 15       │
│  🚗 Entry       │  OCCUPIED:    5    REVENUE:   ₹1,850    │
│  💳 Exit & Bill ├────────────────────────────────────────┤
│  🅿️ Slots       │  [●] Real-time Vector Occupancy Donut  │
│  📋 Records     │  [●] Live Parking Activity Stream      │
│  👥 Employees   │  [●] Daily Revenue Trend Bar Chart     │
│  🐛 Bug Tracker │                                        │
│  📈 Reports     │  Theme: [☀️ Light / 🌙 Dark]   User: Admin│
└─────────────────┴────────────────────────────────────────┘
```

---

## 🌟 Key Features

1. **Role-Based Access Control (RBAC)**:
   - **Administrator**: Full privileges (dynamic slot capacity, custom slot pricing, employee management, financial analytics, defect resolution).
   - **Parking Attendant**: Operational privileges (vehicle entry, checkout, fee collection, thermal receipt generation, defect reporting).
   - Enforced by backend services (`services/auth_service.py`), not just UI button visibility.
2. **Dynamic Slot Capacity Management**:
   - The total number of parking slots is **not fixed**. Administrators can expand (e.g. 20 to 30) or reduce capacity on demand.
   - **Safety Rules**: Expansion generates sequential slots (`P021`, `P022`, ...); contraction verifies that no target slot is occupied. Slots with past transaction history are safely retired (`is_enabled = 0`) to preserve financial records and foreign key integrity.
3. **Individual Slot Pricing & Multi-Tier Billing**:
   - Every slot can have an individual tariff and category (`Standard`, `Premium`, `VIP`, `Disabled/EV`).
   - Standard-library `Decimal` calculations eliminate floating-point rounding errors.
   - Built-in free grace period (15 minutes), hourly ceiling rounding, vehicle multipliers (Car 1.0x, Bike 0.5x, Scooter 0.5x, Other 1.5x), and minimum charge rules.
   - Historical receipts permanently preserve the rate snapshot taken at entry.
4. **Seamless Dark Mode & Light Mode**:
   - Instant theme toggle in top navigation bar.
   - Selection persists across application restarts in SQLite `system_settings`.
5. **Zero-Dependency Vector Chart Components**:
   - Pure Tkinter/CTk Canvas vector charts (`DonutChart` and `BarChart`) with responsive scaling and zero C-extension compile errors.
6. **TQM Q09 Dedicated Bug Tracker**:
   - Complete defect register tracking Bug ID, Title, Severity, Priority, Status, Reproduction Steps, and Resolution Notes.
   - Pareto defect analysis tools and CSV export.
7. **Comprehensive Audit Trail**:
   - Immutable audit logs for all logins, entries, checkouts, capacity adjustments, fee changes, and account updates.

---

## 📁 Project Structure

```
Parking-Management-/
├── main.py                     # Application bootstrap and lifecycle runner
├── requirements.txt           # Pinned dependencies (customtkinter, packaging, darkdetect)
├── README.md                  # Master repository documentation
├── .gitignore                 # Local database, log, cache, and backup exclusions
│
├── config/
│   ├── settings.py            # App settings, paths, billing defaults, and constants
│   └── theme.py               # Dark and Light color palettes, fonts, and slot badges
│
├── database/
│   ├── connection.py          # SQLite connection manager with WAL mode and foreign keys
│   ├── schema.py              # Normalized DDL tables, check constraints, and default seeds
│   ├── migrations.py          # Versioned schema migration runner
│   └── repositories.py        # 100% Parameterized SQL query methods
│
├── models/
│   ├── user.py                # User and Role dataclasses
│   ├── parking_slot.py        # Slot entity and status helper
│   ├── vehicle_record.py      # Entry, exit, and billing snapshot entity
│   └── bug_report.py          # TQM Q09 Defect record entity
│
├── services/
│   ├── auth_service.py        # PBKDF2 authentication, session manager, and RBAC
│   ├── parking_service.py     # Vehicle entry, exit, duration calculation, and receipts
│   ├── pricing_service.py     # Multi-tier Decimal billing, grace periods, and rate history
│   ├── capacity_service.py    # Dynamic capacity expansion and safe contraction
│   ├── employee_service.py    # Staff account provisioning and password resets
│   ├── bug_service.py         # Defect lifecycle and Pareto metrics
│   └── report_service.py      # Revenue aggregation, trend analysis, and CSV export
│
├── ui/
│   ├── main_window.py         # Main desktop window with responsive sidebar and topbar
│   ├── login_view.py          # Modern centered card login and first-run setup wizard
│   ├── dashboard_view.py      # Executive KPI cards, vector donut chart, and activity stream
│   ├── entry_view.py          # Vehicle entry form with live pricing preview
│   ├── exit_view.py           # Vehicle checkout search, billing breakdown, and receipt modal
│   ├── slots_view.py          # Interactive grid of slots, category filters, and rate modal
│   ├── records_view.py        # Searchable history table with 1-click CSV export
│   ├── employee_view.py       # Staff management, role assignment, and status toggles
│   ├── bug_tracker_view.py    # Dedicated defect capture, lifecycle updates, and CSV export
│   ├── reports_view.py        # Financial trends, vehicle distribution, and analytics
│   └── components/
│       ├── stat_card.py       # Standardized metric card widget
│       ├── vector_chart.py    # Canvas-based vector Donut and Bar charts
│       └── toast.py           # Toast notification alerts
│
├── utils/
│   ├── security.py            # PBKDF2-HMAC-SHA256 password hashing and random salting
│   ├── validators.py          # Regex and boundary input validators
│   ├── logger.py              # Diagnostic rotating file logger and audit trail recorder
│   ├── exceptions.py          # Domain-specific custom exception classes
│   ├── helpers.py             # Date, duration, and currency formatters
│   └── seed_demo.py           # Optional realistic demonstration data generator
│
├── tests/                     # 63 Automated Regression Tests
│   ├── test_auth.py           # Password hashing and salt uniqueness
│   ├── test_auth_service.py   # RBAC and session state tests
│   ├── test_validation.py     # Input boundary and regex tests
│   ├── test_database.py       # Foreign keys, check constraints, and rollbacks
│   ├── test_pricing.py        # Decimal billing, grace periods, and multipliers
│   ├── test_capacity.py       # Safe capacity expansion and contraction
│   ├── test_parking.py        # Operations, duplicate check, and receipt generation
│   ├── test_employee.py       # Employee CRUD and lockout protection
│   ├── test_bug_tracker.py    # Defect lifecycle and statistics
│   ├── test_reports.py        # Analytics aggregations and CSV export
│   └── test_ui_components.py  # Headless component lifecycle tests
│
└── docs/                      # Complete TQM BBAT104 Documentation
    ├── SRS.md                 # Software Requirements Specification
    ├── SYSTEM_ARCHITECTURE.md # Architecture, sequence flows, and component diagram
    ├── DATABASE_DESIGN.md     # Database ERD and schema dictionary
    ├── USER_MANUAL.md         # Operational manual for Admin and Attendants
    ├── TQM_EVIDENCE.md        # Q09 defect reduction metrics and evidence
    ├── TEST_REPORT.md         # Automated test execution report and RTM
    ├── FMEA.md                # Failure Mode and Effects Analysis with RPNs
    ├── SIPOC.md               # Suppliers, Inputs, Process, Outputs, Customers
    ├── CTQ_TREE.md            # Critical to Quality tree and measurement metrics
    ├── PARETO_ANALYSIS.md     # Defect frequency Pareto analysis
    ├── FISHBONE_ANALYSIS.md   # Ishikawa 6M root cause analysis
    └── PDCA_LOG.md            # Deming Plan-Do-Check-Act quality improvement log
```

---

## 🚀 Installation & Quickstart

### Prerequisites
- Python 3.10, 3.11, 3.12, 3.13, or 3.14.
- Windows 10 or Windows 11.

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Launch the Application

**Desktop Application (CustomTkinter):**
```bash
python main.py
```

**Web Application (Browser / Website Edition):**
```bash
python web_app.py --open
```
Open `http://127.0.0.1:8000` in any browser, or deploy online to Render, Railway, PythonAnywhere, or Docker using the step-by-step instructions in [Web Deployment Guide](docs/WEB_DEPLOYMENT_GUIDE.md).

*On your very first run (desktop or web), ParkSmart will prompt you to set your initial Administrator account.*

### 3. Optional: Seed Demonstration Data
If evaluating the system with realistic sample data:
```bash
python main.py --demo
# or start the web server with demo data directly:
python web_app.py --demo --open
```
This initializes demo accounts:
- **Admin**: `admin` / `Admin@1234`
- **Attendant**: `attendant_demo` / `Attendant@1234`
- Sample active and exited vehicles with printable receipts.

---

## 🧪 Running Automated Tests

ParkSmart includes **63 automated test cases** covering every business rule, security boundary, and database constraint.

Run all tests:
```bash
python -m unittest discover tests
```

Output:
```text
----------------------------------------------------------------------
Ran 63 tests in 3.849s

OK (100% Pass Rate, 0 Failures, 0 Errors)
```

---

## 📑 TQM Quality Documentation (BBAT104)

All documentation is located in the [`docs/`](docs/) directory:
- [Software Requirements Specification (SRS)](docs/SRS.md)
- [System Architecture & Flows](docs/SYSTEM_ARCHITECTURE.md)
- [Database Design & ERD](docs/DATABASE_DESIGN.md)
- [User Manual](docs/USER_MANUAL.md)
- [TQM Q09 Evidence Report](docs/TQM_EVIDENCE.md)
- [Test Report & Traceability Matrix](docs/TEST_REPORT.md)
- [Failure Mode & Effects Analysis (FMEA)](docs/FMEA.md)
- [SIPOC Diagram](docs/SIPOC.md)
- [Critical To Quality (CTQ) Tree](docs/CTQ_TREE.md)
- [Pareto Analysis](docs/PARETO_ANALYSIS.md)
- [Fishbone (Ishikawa) Analysis](docs/FISHBONE_ANALYSIS.md)
- [Deming PDCA Improvement Log](docs/PDCA_LOG.md)

---

## 🛡️ License & Academic Integrity
Developed for academic course **BBAT104 — Total Quality Management**. All rights reserved.
