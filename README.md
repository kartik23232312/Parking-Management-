# ParkSmart — Smart Parking Management System
### Total Quality Management (TQM) Project — BBAT104
**Assigned Quality Goal:** **Q09 — Reduce Bugs**  
**Engineering Methodology:** Poka-Yoke (Mistake-Proofing), Zero Defects, Layered Architecture, Automated Regression Testing  
**Technology Stack:** Python 3 (Standard-Library WSGI + REST API), HTML5 / CSS3 / Vanilla JS SPA, SQLite (WAL Mode, Parameterized Queries, ACID Transactions), Decimal Financial Arithmetic  
**Target Platform:** Modern Web Browsers & Cloud Hosting (Render, Railway, PythonAnywhere, Docker, Local Browser)  

---

## 🅿️ Project Overview

**ParkSmart** is an enterprise-grade web application for multi-floor parking management, engineered from the ground up to eliminate operational and software bugs. Built for commercial parking buildings, corporate garages, and municipal facilities, it delivers multi-floor occupancy monitoring, dynamic floor and slot management, vehicle-type hourly billing, printable/downloadable official receipts, employee account management, and a dedicated software defect tracker conforming to **TQM Quality Goal Q09 (Reduce Bugs)**.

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

1. **Strict Role-Based Access Control (RBAC & Separation of Duties)**:
   - **Administrator**: Administrative control only — manages building floors, adds/retires parking slots, updates slot status, configures vehicle-type hourly pricing & billing rules, manages employee accounts, reviews financial reports, and tracks defects. Administrators are explicitly blocked from vehicle entry and checkout operations.
   - **Parking Attendant**: Gate & cashier operations — registers vehicle entries with strict RTO/BH registration plate validation, processes exits & checkout billing, prints/downloads official receipts, views records, and reports defects.
   - Enforced at the Python backend service layer and REST API (`services/auth_service.py`, `services/parking_service.py`, `web/app.py`), not just UI visibility.
2. **Multi-Floor Building & Dynamic Slot Management**:
   - Organize parking bays across multiple floors (`Ground Floor`, `Floor 1`, plus dynamically added floors).
   - Administrators can expand or contract capacity per floor or add new floors with custom slot counts and prefixes.
   - **Safety Rules**: Contraction verifies no target slot is occupied; slots with historical records are safely disabled (`is_enabled = 0`) to preserve financial audit integrity.
3. **Vehicle-Type Pricing & Official Receipts**:
   - Uniform parking bays (`General`) with hourly pricing determined strictly by **Vehicle Type** (`Car`, `Bike`, `Scooter`, `Other`).
   - Standard-library `Decimal` calculations eliminate floating-point rounding errors.
   - Built-in free grace period (15 minutes), hourly ceiling rounding, and minimum charge rules.
   - Historical receipts permanently preserve the rate snapshot taken at entry and can be printed/saved as PDF or downloaded directly as PNG or HTML.
4. **Seamless Dark Mode & Light Mode**:
   - Instant theme toggle in the web header persisted across sessions.
5. **Zero-Dependency Responsive Web Architecture**:
   - Served by Python's built-in WSGI engine (`web/app.py`) with pure SVG charts and Canvas receipts — zero heavy frontend build tools or framework compilation errors.
6. **TQM Q09 Dedicated Bug Tracker**:
   - Complete defect register tracking Bug ID, Title, Severity, Priority, Status, Reproduction Steps, and Resolution Notes.
   - Pareto defect analysis tools and CSV export.
7. **Comprehensive Audit Trail**:
   - Immutable audit logs for all logins, entries, checkouts, capacity adjustments, fee changes, and account updates.

---

## 📁 Project Structure

```
Parking-Management-/
├── main.py                     # Website bootstrap launcher (delegates to web_app.py)
├── web_app.py                  # Local WSGI web server CLI runner (--host, --port, --open, --demo)
├── wsgi.py                     # Cloud WSGI entry point (Render, Railway, PythonAnywhere, Gunicorn)
├── requirements.txt            # Web server requirements (gunicorn for Linux cloud deploy)
├── requirements-web.txt        # Minimal cloud deployment requirements
├── Procfile                    # Process definition for Render / Railway
├── render.yaml                 # One-click Render Blueprint configuration
├── Dockerfile                  # Container image for cloud deployment
├── README.md                   # Master repository documentation
├── .gitignore                  # Local database, log, cache, and backup exclusions
│
├── config/
│   └── settings.py            # App settings, paths, vehicle-type rates, and constants
│
├── database/
│   ├── connection.py          # SQLite connection manager with WAL mode and foreign keys
│   ├── schema.py              # Normalized DDL tables, check constraints, and default seeds
│   ├── migrations.py          # Versioned schema migration runner (v1-v4)
│   └── repositories.py        # 100% Parameterized SQL query methods
│
├── models/
│   ├── user.py                # User and Role dataclasses
│   ├── floor.py               # ParkingFloor entity and floor metrics
│   ├── parking_slot.py        # Slot entity and status helper
│   ├── vehicle_record.py      # Entry, exit, and billing snapshot entity
│   └── bug_report.py          # TQM Q09 Defect record entity
│
├── services/
│   ├── auth_service.py        # PBKDF2 authentication, session manager, and strict RBAC
│   ├── parking_service.py     # Multi-floor entry, exit, duration calculation, and receipts
│   ├── pricing_service.py     # Vehicle-type Decimal billing, grace periods, and rate rules
│   ├── capacity_service.py    # Multi-floor capacity expansion and safe contraction
│   ├── employee_service.py    # Staff account provisioning and password resets
│   ├── bug_service.py         # Defect lifecycle and Pareto metrics
│   └── report_service.py      # Revenue aggregation, floor summaries, and CSV export
│
├── web/
│   ├── app.py                 # WSGI router, REST API endpoints, and static file server
│   ├── session.py             # HMAC-SHA256 signed HTTP-only cookie session manager
│   └── static/
│       ├── index.html         # Single-page web application shell
│       ├── styles.css         # Dark & Light themes, responsive layout, print receipt styles
│       ├── app.js             # Interactive SPA UI, SVG charts, and PNG/HTML receipt downloads
│       └── favicon.svg        # Brand vector icon
│
├── utils/
│   ├── security.py            # PBKDF2-HMAC-SHA256 password hashing and random salting
│   ├── validators.py          # Strict RTO/BH vehicle plate and input boundary validators
│   ├── logger.py              # Diagnostic rotating file logger and audit trail recorder
│   ├── exceptions.py          # Domain-specific custom exception classes
│   ├── helpers.py             # Date, duration, and currency formatters
│   └── seed_demo.py           # Optional realistic demonstration data generator
│
├── tests/                     # 71 Automated Regression Tests
│   ├── test_auth.py           # Password hashing and salt uniqueness
│   ├── test_auth_service.py   # RBAC and session state tests
│   ├── test_validation.py     # Strict vehicle plate regex and boundary tests
│   ├── test_database.py       # Foreign keys, check constraints, and rollbacks
│   ├── test_pricing.py        # Vehicle-type Decimal billing, grace periods, and rules
│   ├── test_capacity.py       # Safe capacity expansion and contraction
│   ├── test_parking.py        # Operations, duplicate check, and receipt generation
│   ├── test_employee.py       # Employee CRUD and lockout protection
│   ├── test_bug_tracker.py    # Defect lifecycle and statistics
│   ├── test_reports.py        # Analytics aggregations and CSV export
│   ├── test_multi_floor_and_rbac.py # Multi-floor management & Admin vs Attendant guards
│   ├── test_web_app.py        # WSGI HTTP routing, auth cookies, and end-to-end API flow
│   └── test_tqm_deliverables.py # TQM Excel workbooks XML and formula integrity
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
- Python 3.10+ (standard library only for local web execution).
- Any modern web browser (Chrome, Edge, Firefox, Safari).

### 1. Optional Cloud Dependency Setup
Running locally requires **no `pip install`** (uses Python's built-in `wsgiref` WSGI server and SQLite3). For Linux cloud production deployment with Gunicorn:
```bash
pip install -r requirements.txt
```

### 2. Launch the Website

```bash
python main.py --open
# or equivalently:
python web_app.py --open
```
Open `http://127.0.0.1:8000` in any browser, or deploy online to Render, Railway, PythonAnywhere, or Docker using the step-by-step instructions in [Web Deployment Guide](docs/WEB_DEPLOYMENT_GUIDE.md).

*On your very first visit, ParkSmart's website will display a Setup Wizard to create your initial Administrator account.*

### 3. Optional: Seed Demonstration Data
If evaluating the system with realistic sample data:
```bash
python main.py --demo --open
# or:
python web_app.py --demo --open
```
This initializes demo accounts:
- **Admin**: `admin` / `Admin@1234`
- **Attendant**: `attendant_demo` / `Attendant@1234`
- Sample active and exited vehicles with printable receipts.

---

## 🧪 Running Automated Tests

ParkSmart includes **71 automated test cases** covering business rules, strict RBAC & multi-floor management, security boundaries, database constraints, vehicle-type billing, the Web WSGI/REST API, and TQM Excel deliverable integrity.

Run all tests:
```bash
python -m unittest discover tests
```

Output:
```text
----------------------------------------------------------------------
Ran 71 tests in 1.915s

OK (100% Pass Rate, 0 Failures, 0 Errors)
```

---

## 📑 TQM Quality Documentation & Review 3/4 Deliverables (BBAT104)

### 📊 Excel Workbooks (`docs/tqm_deliverables/`)
- [Stakeholder Analysis Sheet (`ParkSmart_Stakeholder_Analysis.xlsx`)](docs/tqm_deliverables/ParkSmart_Stakeholder_Analysis.xlsx)
- [Module-Process FMEA with Calculated RPN (`ParkSmart_FMEA_Analysis.xlsx`)](docs/tqm_deliverables/ParkSmart_FMEA_Analysis.xlsx)
- [House of Quality / QFD Matrix (`ParkSmart_House_of_Quality.xlsx`)](docs/tqm_deliverables/ParkSmart_House_of_Quality.xlsx)

### 📄 Markdown Documentation (`docs/`)
All documentation is located in the [`docs/`](docs/) directory:
- [House of Quality (HOQ / QFD)](docs/HOUSE_OF_QUALITY.md)
- [Web Deployment & Cloud Upload Guide](docs/WEB_DEPLOYMENT_GUIDE.md)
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
