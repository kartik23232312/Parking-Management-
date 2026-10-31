# Ishikawa Fishbone (Cause-and-Effect) Analysis
## ParkSmart — TQM Quality Goal Q09: Reduce Bugs
**Problem Statement:** Software Defects and Inconsistencies in Parking Operations & Billing  
**Analysis Framework:** 6M Model (People, Methods, Machines, Materials, Measurement, Environment)

---

## 1. Fishbone Diagram Structure

```
                         CAUSE                                              EFFECT
 ─────────────────────────────────────────────────────────────────┐
  PEOPLE                     METHODS                  MACHINES     │
   ├─ Typo in license plate   ├─ Lack of ACID tx       ├─ Python 3.14  │
   ├─ Accidental deactivation ├─ Monolithic script     │  C-compiler   │
   │  of sole administrator   ├─ Weak password policy  │  wheel absence│
   └─ Attendant confusion     └─ Floating-point float  └─ SQLite busy  │
      on slot tariffs            rounding arithmetic      database lock│
                                                                   ├──> [ SOFTWARE DEFECTS
  MATERIALS / DATA           MEASUREMENT              ENVIRONMENT  │      & INACCURACIES ]
   ├─ Malformed input text    ├─ Missing unit tests    ├─ Windows 10/11│
   ├─ Inactive user records   ├─ No code coverage metric  high-DPI text│
   ├─ Negative fee values     ├─ Unlogged exceptions   │  scaling shift│
   └─ Orphaned slot IDs       └─ Fabricated defect     └─ Multi-thread │
                                 monitoring data          race condition
 ─────────────────────────────────────────────────────────────────┘
```

---

## 2. Root Cause Breakdown & ParkSmart Countermeasures

### 2.1 People (Human Factors)
- **Root Cause**: Attendants making typographic errors when typing license plate numbers (e.g. entering lowercase letters or extra whitespace).
  - *Countermeasure*: Programmatic normalization in `validators.py` converting all plates to standard uppercase with extra whitespace stripped.
- **Root Cause**: An administrator accidentally deactivating their own account, locking everyone out of management.
  - *Countermeasure*: Enforced business rule in `auth_service.py` rejecting deactivation if the target is the only remaining active administrator.

### 2.2 Methods (Processes & Architecture)
- **Root Cause**: Putting all code in a single `main.py` monolithic file, causing unintended side effects when modifying one feature.
  - *Countermeasure*: Modular 7-tier separation (Config, Models, Repositories, Services, UI, Utils, Tests).
- **Root Cause**: Using IEEE-754 `float` for monetary calculations resulting in precision loss (e.g. ₹30.0000004).
  - *Countermeasure*: Standardized 100% of financial calculations on `decimal.Decimal` with explicit `ROUND_HALF_UP` rounding.

### 2.3 Machines & Tools (Software Environment & Libraries)
- **Root Cause**: Heavy third-party C-compiled visualization libraries (e.g. `matplotlib`) failing to build from source on modern Python 3.14 installations on Windows without C++ build tools.
  - *Countermeasure*: Developed zero-dependency native Canvas vector chart components (`DonutChart`, `BarChart`) running pure Tkinter/CTk Canvas.
- **Root Cause**: SQLite file locked errors when simultaneous transactions occur.
  - *Countermeasure*: Enabled Write-Ahead Logging (`PRAGMA journal_mode = WAL;`) and added a 15-second busy timeout.

### 2.4 Materials & Data (Inputs & Storage Integrity)
- **Root Cause**: Deleting a parking slot when reducing capacity while past transaction records reference that slot, causing foreign key violations or data corruption.
  - *Countermeasure*: Implemented slot retirement: slots with historical transactions are disabled (`is_enabled=0`, `status='Maintenance'`) rather than hard deleted.
- **Root Cause**: Negative or invalid parking tariffs accepted by the database.
  - *Countermeasure*: SQLite `CHECK(base_hourly_rate >= 0.0)` constraint combined with `validate_parking_fee()` boundary checks.

### 2.5 Measurement (Testing & QA Verification)
- **Root Cause**: Releasing software without comprehensive automated verification.
  - *Countermeasure*: Developed 63 automated unit and integration tests covering boundary conditions, role permissions, and capacity transitions with 100% pass verification.
- **Root Cause**: Silent exception suppression (`except: pass`).
  - *Countermeasure*: Strict custom domain exception hierarchy (`ParkSmartError`) and structured rotating diagnostic logging (`utils/logger.py`).

### 2.6 Environment (Operating System & Display)
- **Root Cause**: Windows DPI scaling distorting layouts or clipping form action buttons.
  - *Countermeasure*: Resizable root window with strict minimum dimensions (`1050x680`) and scrollable containers (`CTkScrollableFrame`).

