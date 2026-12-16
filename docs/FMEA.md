# Failure Mode and Effects Analysis (FMEA)
## ParkSmart — TQM Quality Goal Q09: Reduce Bugs
**Evaluation Standard:** AIAG/VDA FMEA Standard  
**Formula:** $\text{Risk Priority Number (RPN)} = \text{Severity (S)} \times \text{Occurrence (O)} \times \text{Detection (D)}$  
**Rating Scales:** 1 (Lowest Risk / Readily Detected) to 10 (Highest Severity / Undetectable)  
**Excel Workbook (Formula-Driven, Module & Process Mapped):** [`docs/tqm_deliverables/ParkSmart_FMEA_Analysis.xlsx`](tqm_deliverables/ParkSmart_FMEA_Analysis.xlsx)

---

## 1. Module & Process FMEA Analysis Matrix

| Item # | Layer | Project Module | Process / Function | Potential Failure Mode | Potential Failure Effects | Potential Causes | Init S | Init O | Init D | Init RPN | Corrective Action (Poka-Yoke) | Rev S' | Rev O' | Rev D' | Rev RPN | Reduction |
|---|---|---|---|---|---|---|:---:|:---:|:---:|:---:|---|:---:|:---:|:---:|:---:|:---:|
| **F-01** | Services | `services/capacity_service.py` | `update_capacity()` | Deleting a slot while a vehicle is parked | Vehicle record orphaned; loss of billing tracking | Admin reduces capacity without checking occupancy | 8 | 5 | 6 | **240** | Pre-contraction occupancy check raises `CapacityError` and aborts transaction. | 8 | 1 | 2 | **16** | 93.3% |
| **F-02** | Services | `services/capacity_service.py` | `update_capacity()` | Deleting slots with historical transactions | Foreign key violation; historic receipts lose slot info | SQLite `ON DELETE RESTRICT` or hard delete | 9 | 4 | 5 | **180** | Safe slot retirement: historical slots marked `is_enabled=0, status='Maintenance'`. | 9 | 1 | 1 | **9** | 95.0% |
| **F-03** | Services | `services/pricing_service.py` | `calculate_bill()` | Floating-point rounding drift (e.g. ₹30.0000004) | Financial audit mismatches; customer overcharging | Standard `float` IEEE-754 inaccuracy | 6 | 7 | 4 | **168** | Refactored billing engine to `Decimal` with `ROUND_HALF_UP` quantizing. | 6 | 1 | 1 | **6** | 96.4% |
| **F-04** | Services | `services/parking_service.py` | `register_entry()` | Same vehicle registered twice concurrently | Duplicate slot allocation; occupancy skew | Attendant re-enters plate or double-clicks | 7 | 6 | 4 | **168** | Added `get_active_by_vehicle()` check; raises `DuplicateVehicleError` / HTTP `409`. | 7 | 1 | 1 | **7** | 95.8% |
| **F-05** | Services | `services/employee_service.py` | `toggle_status()` | Admin deactivates the only active Admin | Total system lockout; no admin access | Missing cardinality guard on self-deactivation | 9 | 3 | 5 | **135** | Safeguard blocks deactivation when `count_active_admins() <= 1`. | 9 | 1 | 1 | **9** | 93.3% |
| **F-06** | Security | `utils/security.py` | `hash_password()` | Plaintext password leakage from DB file | Unauthorized access & credential compromise | Unhashed or unsalted password storage | 10 | 3 | 4 | **120** | Enforced PBKDF2-HMAC-SHA256 (100k iterations), 16-byte random salt, constant-time verify. | 10 | 1 | 1 | **10** | 91.7% |
| **F-07** | Security | `utils/validators.py` | `validate_parking_fee()` | Negative or malformed parking fee accepted | Corrupt revenue statistics; system error | Missing numeric boundary validation | 7 | 4 | 4 | **112** | Added `Decimal >= 0.00` validator and SQLite `CHECK(base_hourly_rate >= 0.0)`. | 7 | 1 | 1 | **7** | 93.8% |
| **F-08** | Database | `database/connection.py` | `get_connection()` | SQLite `database is locked` on concurrent writes | Transaction crash during entry/checkout | Default rollback journal blocking readers/writers | 7 | 4 | 4 | **112** | Enabled `PRAGMA journal_mode = WAL`, 15s timeout, and per-request web connections. | 7 | 1 | 2 | **14** | 87.5% |
| **F-09** | Database | `database/repositories.py` | Parameterized SQL | SQL injection or orphaned foreign key rows | DB corruption or unauthorized queries | String-formatted SQL or disabled FK enforcement | 9 | 3 | 4 | **108** | 100% parameterized `?` queries and `PRAGMA foreign_keys = ON` per connection. | 9 | 1 | 1 | **9** | 91.7% |
| **F-10** | Desktop UI | `ui/components/toast.py` | `Toast.pack()` | `TclError` geometry conflict (`pack` inside `grid`) | Entry succeeds in DB but UI displays TclError | Mixing `pack` and `grid` in CTk frame | 6 | 6 | 5 | **180** | Rewrote `Toast` using `.place(relx=0.5, y=14)` with safe `pack`/`grid` overrides. | 6 | 1 | 1 | **6** | 96.7% |
| **F-11** | Desktop UI | `ui/main_window.py` & `ui/slots_view.py` | Sidebar & Edit Modal | Light Mode nav invisible & Edit Slot Save clipped | Unreadable nav items; unable to click Save | Low-contrast light tuple (`gray80`) & 380px modal | 5 | 6 | 4 | **120** | Set nav color `("#111827", "#E5E7EB")`; expanded Edit Slot dialog to `420x500`. | 5 | 1 | 1 | **5** | 95.8% |
| **F-12** | Web Layer | `web/session.py` & `web/app.py` | `resolve_authenticated_user()` | Deactivated user or forged cookie accesses Admin API | Unauthorized capacity/pricing/staff edits | Trusting unsigned cookies or stale role state | 9 | 4 | 4 | **144** | HMAC-SHA256 `HttpOnly` cookies + live DB `is_active` check & `AuthService` RBAC. | 9 | 1 | 1 | **9** | 93.8% |
| **F-13** | Web Layer | `web/app.py` | `_handle_static()` | Path traversal exposing DB or config files | Source or SQLite file leak over HTTP | Unchecked static URL path joining | 9 | 3 | 5 | **135** | Whitelisted static files + `Path.resolve()` containment check inside `web/static`. | 9 | 1 | 1 | **9** | 93.3% |
| **F-14** | QA & Reports | `services/report_service.py` & `tests/` | `get_daily_revenue_trend()` | Date-hardcoded tests failing / unsafe DOM output | False test failures or web XSS on inputs | Static `2026-10-31` fixture & raw HTML strings | 6 | 4 | 4 | **96** | Dynamic `datetime.now()` test dates + `escapeHtml()` across all browser templates. | 6 | 1 | 1 | **6** | 93.8% |
| **F-15** | Database | `database/migrations.py` | `migrate_v4_repair_fk()` | Legacy FK pointing to dropped `parking_slots_legacy_v2` | `no such table` error on vehicle entry | SQLite rename during `v2`/`v3` altered child FK reference | 9 | 4 | 5 | **180** | Added `v4` migration repairing stale FKs on `parking_records` safely. | 9 | 1 | 1 | **9** | 95.0% |
| **F-16** | Services | `services/parking_service.py` & `validators.py` | `register_entry()` / `validate_plate()` | Admin performs gate check-in or invalid plates stored | Duty-separation breach & corrupt plate data | Missing attendant-only guard & permissive plate check | 8 | 5 | 4 | **160** | Enforced `require_attendant_only()` (HTTP 403) & strict RTO/BH regex. | 8 | 1 | 1 | **8** | 95.0% |

---

## 2. Architecture Layer Risk Summary

| Architecture Layer | Failure Modes | Total Initial RPN | Avg Initial RPN | Avg Revised RPN | Layer Risk Reduction |
|---|:---:|:---:|:---:|:---:|:---:|
| **Services** (`services/`) | 6 | 1051 | 175.2 | 9.2 | **94.8%** |
| **Security** (`utils/`) | 2 | 232 | 116.0 | 8.5 | **92.7%** |
| **Database** (`database/`) | 3 | 400 | 133.3 | 10.7 | **92.0%** |
| **Desktop UI** (`ui/` historical Review 2) | 2 | 300 | 150.0 | 5.5 | **96.3%** |
| **Web Layer** (`web/`) | 2 | 279 | 139.5 | 9.0 | **93.5%** |
| **QA & Reports** (`services/report_service.py`, `tests/`) | 1 | 96 | 96.0 | 6.0 | **93.8%** |
| **OVERALL SYSTEM** | **16** | **2358** | **147.4** | **8.7** | **94.1%** |

---

## 3. RPN Reduction Analysis

```mermaid
xychart-beta
    title "Module-Mapped FMEA RPN Before vs After Corrective Action (TQM Q09)"
    x-axis ["F-01", "F-02", "F-03", "F-04", "F-05", "F-06", "F-07", "F-08", "F-09", "F-10", "F-11", "F-12", "F-13", "F-14", "F-15", "F-16"]
    y-axis "Risk Priority Number (RPN)" 0 --> 260
    bar [240, 180, 168, 168, 135, 120, 112, 112, 108, 180, 120, 144, 135, 96, 180, 160]
    line [16, 9, 6, 7, 9, 10, 7, 14, 9, 6, 5, 9, 9, 6, 9, 8]
```

### Key Takeaways
1. **Average RPN reduced by 94.1%** (from **147.4** down to **8.7** across 16 failure modes spanning every module in the project).
2. **All Critical & High Risks Eliminated**: Every post-mitigation RPN is $\le 16$, verified continuously by the 71-test automated `unittest` regression suite.
