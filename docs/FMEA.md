# Failure Mode and Effects Analysis (FMEA)
## ParkSmart — TQM Quality Goal Q09: Reduce Bugs
**Evaluation Standard:** AIAG/VDA FMEA Standard  
**Formula:** $\text{Risk Priority Number (RPN)} = \text{Severity (S)} \times \text{Occurrence (O)} \times \text{Detection (D)}$  
**Rating Scales:** 1 (Lowest Risk / Readily Detected) to 10 (Highest Severity / Undetectable)

---

## 1. FMEA Analysis Matrix

| Item # | Process / Subsystem | Potential Failure Mode | Potential Failure Effects | Potential Causes | Initial S | Initial O | Initial D | Initial RPN | Recommended Corrective Action (Poka-Yoke) | Revised S | Revised O | Revised D | Revised RPN |
|---|---|---|---|---|:---:|:---:|:---:|:---:|---|:---:|:---:|:---:|:---:|
| **F-01** | **Slot Decommissioning** | Deleting a slot while a vehicle is parked | Vehicle record orphaned; loss of billing tracking | Admin reduces capacity without checking current occupancy | 8 | 5 | 6 | **240** | Added programmatic pre-contraction check: if any candidate slot is `Occupied`, raise `CapacityError` and abort transaction. | 8 | 1 | 2 | **16** |
| **F-02** | **Historical Reporting** | Deleting slots with historical transactions | Foreign key violation; historic receipts cannot resolve slot metadata | SQLite `CASCADE` or hard delete on slot deletion | 9 | 4 | 5 | **180** | Implemented slot retirement: slots with history are preserved and marked `is_enabled=0, status='Maintenance'`. | 9 | 1 | 1 | **9** |
| **F-03** | **Fee Calculation** | Floating-point rounding discrepancies (e.g. ₹30.0000004) | Financial audit mismatches, customer overcharging | Python standard `float` IEEE-754 inaccuracy | 6 | 7 | 4 | **168** | Refactored calculation engine to use standard-library `Decimal` with explicit `ROUND_HALF_UP` quantizing. | 6 | 1 | 1 | **6** |
| **F-04** | **Vehicle Entry** | Same vehicle registered twice concurrently | Duplicate slot allocation; inventory skew | Attendant re-enters plate or duplicate click | 7 | 6 | 4 | **168** | Added active query check `get_active_by_vehicle()` in `register_entry()`; raises `DuplicateVehicleError`. | 7 | 1 | 1 | **7** |
| **F-05** | **Account Administration** | Admin deactivates their own only active admin account | System lockout; nobody can access administrative panel | Accidental status toggle on self in UI | 9 | 3 | 5 | **135** | Added immutable safeguard in `toggle_status`: reject deactivation if `count_active_admins() <= 1`. | 9 | 1 | 1 | **9** |
| **F-06** | **Credential Storage** | Plaintext password leakage from database file | Security breach; unauthorized attendant access | Weak or unhashed password storage | 10 | 3 | 4 | **120** | Enforced PBKDF2-HMAC-SHA256 (100k iterations) with 16-byte random salt. Constant-time verification. | 10 | 1 | 1 | **10** |
| **F-07** | **Data Entry** | Negative or malformed parking fees accepted | Corrupt revenue statistics; system crash | User enters negative number or text string in fee box | 7 | 4 | 4 | **112** | Added `validate_parking_fee` boundary checks (`Decimal >= 0.00`) and SQLite `CHECK(base_hourly_rate >= 0.0)`. | 7 | 1 | 1 | **7** |
| **F-08** | **Database Concurrency** | SQLite `database is locked` error on simultaneous read/write | Transaction crash; attendant interrupted during entry | Default SQLite rollback journal mode | 7 | 4 | 4 | **112** | Enabled Write-Ahead Logging (`PRAGMA journal_mode = WAL;`) and 15.0 second busy timeout. | 7 | 1 | 2 | **14** |

---

## 2. RPN Reduction Analysis

```mermaid
xychart-beta
    title "Failure Mode RPN Before vs After Corrective Action (TQM Q09)"
    x-axis ["F-01 Slot", "F-02 History", "F-03 Float", "F-04 Duplicate", "F-05 Lockout", "F-06 Passwords", "F-07 Fees", "F-08 DB Lock"]
    y-axis "Risk Priority Number (RPN)" 0 --> 260
    bar [240, 180, 168, 168, 135, 120, 112, 112]
    line [16, 9, 6, 7, 9, 10, 7, 14]
```

### Key Takeaways
1. **Critical High-Risk Items Addressed**: The three highest risks (F-01: Slot Deletion while Occupied at RPN 240, F-02: Deleting Slots with History at RPN 180, and F-03: Floating-Point Errors at RPN 168) were reduced to negligible risk levels ($\le 16$) through automated programmatic controls.
2. **Elimination of Severe Failure Modes**: All failure modes now feature an Occurrence rating of 1, because automated assertions and database constraints reject the invalid conditions at runtime.

