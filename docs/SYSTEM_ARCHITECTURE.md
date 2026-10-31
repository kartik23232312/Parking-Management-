# System Architecture & Technical Design
## ParkSmart — Smart Parking Management System
**Course:** BBAT104 (TQM) | **Quality Goal:** Q09 — Reduce Bugs

---

## 1. High-Level Architectural Pattern

ParkSmart is architected following the **Layered Architecture (N-Tier)** and **Domain-Driven Design (DDD)** principles. This modular design isolates the User Interface from business logic and database queries, which directly satisfies **TQM Q09 (Reduce Bugs)**:

```mermaid
flowchart TD
    subgraph UI_Layer ["Presentation Layer (CustomTkinter UI)"]
        UI_MW["MainWindow & Sidebar"]
        UI_Dash["DashboardView"]
        UI_Entry["VehicleEntryView"]
        UI_Exit["VehicleExitView"]
        UI_Slots["SlotsView"]
        UI_Rec["RecordsView"]
        UI_Emp["EmployeeView"]
        UI_Bugs["BugTrackerView"]
        UI_Rep["ReportsView"]
    end

    subgraph Service_Layer ["Business Logic & Service Layer"]
        S_Auth["AuthService & SessionManager"]
        S_Park["ParkingService"]
        S_Price["PricingService (Decimal Billing)"]
        S_Cap["CapacityService"]
        S_Emp["EmployeeService"]
        S_Bug["BugService (TQM Q09)"]
        S_Rep["ReportService"]
    end

    subgraph Repo_Layer ["Data Access Layer (Repositories)"]
        R_User["UserRepository"]
        R_Slot["SlotRepository"]
        R_Rec["ParkingRecordRepository"]
        R_Bug["BugRepository"]
        R_Audit["AuditRepository"]
        R_Set["SettingsRepository"]
    end

    subgraph DB_Layer ["Storage Layer (SQLite Engine)"]
        DB_Main[("parksmart.db (WAL Mode, FK Enforced)")]
    end

    subgraph Util_Layer ["Cross-Cutting Utilities"]
        U_Sec["Security (PBKDF2 Hashing)"]
        U_Val["Validators (Regex & Boundary)"]
        U_Log["Rotating Diagnostic Logger"]
        U_Exc["Custom Domain Exceptions"]
    end

    UI_Layer --> Service_Layer
    Service_Layer --> Repo_Layer
    Service_Layer -.-> Util_Layer
    Repo_Layer --> DB_Layer
    Repo_Layer -.-> Util_Layer
```

---

## 2. Component Interactions & Sequences

### 2.1 Vehicle Entry Workflow
1. User enters registration number and selects slot on `VehicleEntryView`.
2. `VehicleEntryView` calls `ParkingService.register_entry()`.
3. `ParkingService` invokes `utils.validators.validate_registration_number()`.
4. `ParkingService` checks `ParkingRecordRepository.get_active_by_vehicle()`:
   - If active vehicle found ➔ raises `DuplicateVehicleError` (blocked).
5. `ParkingService` checks `SlotRepository.get_by_id()`:
   - If slot is occupied or disabled ➔ raises `SlotUnavailableError` (blocked).
6. Inside an ACID database transaction:
   - Snapshots the current slot hourly rate.
   - Inserts `parking_records` row.
   - Updates `parking_slots(status = 'Occupied')`.
   - Records event in `audit_logs`.
7. Commits transaction and updates dashboard metrics.

### 2.2 Vehicle Exit & Checkout Workflow
1. Attendant searches vehicle number or slot on `VehicleExitView`.
2. `ParkingService.search_active_vehicle()` retrieves the active record.
3. `PricingService.calculate_bill()` computes exact duration and monetary charges using `Decimal`:
   - Checks grace period (duration $\le$ 15m ➔ ₹0.00).
   - Computes hours: `ceil(duration / 60)`.
   - Multiplies by vehicle type factor.
   - Enforces minimum charge threshold.
4. On user confirmation:
   - Sets `parking_records(exit_time, duration, amount, receipt_number, payment_status = 'Paid')`.
   - Releases slot: `parking_slots(status = 'Available')`.
   - Writes `audit_logs` entry.
   - Generates formatted monospaced receipt text.

---

## 3. Security Architecture

1. **Authentication**:
   - Standard-library PBKDF2-HMAC-SHA256 with 100,000 rounds.
   - Unique, cryptographically generated 16-byte random hex salt per user.
   - Constant-time comparison (`hmac.compare_digest`) preventing side-channel timing attacks.
   - Passwords never logged, stored in plaintext, or transmitted unhashed.
2. **Authorization**:
   - Backend service methods enforce role checks (`auth_service.require_admin()`).
   - Tamper-resistant: Hiding UI elements is secondary; operations reject unauthorized requests regardless of caller.
3. **Audit Trail**:
   - All logins, logouts, rate changes, capacity adjustments, employee actions, and defect updates record timestamp, user ID, username, and description.

