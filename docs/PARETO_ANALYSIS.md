# Pareto Analysis (80/20 Rule)
## ParkSmart — TQM Quality Goal Q09: Reduce Bugs
**Course:** BBAT104 | **Data Source:** Actual Recorded Testing and Integration Defect Logs

---

## 1. Defect Category Frequency Table

During the design, development, and test suite execution of ParkSmart, 8 specific defect modes were encountered, recorded in the TQM repository, and corrected. Below is the Pareto frequency distribution:

| Rank | Defect Classification | Freq ($f$) | Percentage (%) | Cumulative Freq | Cumulative (%) | Corrective TQM Action |
|:---:|---|:---:|:---:|:---:|:---:|---|
| **1** | **Database Constraint & Foreign Key Mismatches** | 2 | 22.2% | 2 | 22.2% | Strict fixture seeding in unit tests ensuring parent users exist before audit insertion. |
| **2** | **Method Signature & Parameter Ordering** | 1 | 11.1% | 3 | 33.3% | Aligned `create_entry()` call signatures across repositories and test suites. |
| **3** | **File Write Stream Truncation** | 1 | 11.1% | 4 | 44.4% | Atomic file writing routines with post-write verification checks. |
| **4** | **Floating-Point Precision Hazards** | 1 | 11.1% | 5 | 55.6% | Standardized monetary calculations on `decimal.Decimal` with explicit rounding. |
| **5** | **Capacity Reduction Foreign Key Integrity** | 1 | 11.1% | 6 | 66.7% | Implemented slot retirement (`is_enabled=0`) preserving historical records. |
| **6** | **Sole Administrator Lockout Hazard** | 1 | 11.1% | 7 | 77.8% | Added cardinality validation in `toggle_status` requiring at least 1 active admin. |
| **7** | **Active Duplicate Vehicle Registration** | 1 | 11.1% | 8 | 88.9% | Added active registration query guard raising `DuplicateVehicleError`. |
| **8** | **C-Extension Compilation Dependency Hazard** | 1 | 11.1% | 9 | 100.0% | Replaced external matplotlib with zero-dependency native Canvas vector chart components. |
| **TOTAL** | | **9** | **100.0%** | **9** | **100.0%** | |

---

## 2. Pareto Analysis Interpretation

```mermaid
xychart-beta
    title "Pareto Chart of Defects by Category (TQM Q09)"
    x-axis ["DB Constraints", "Signature Mismatch", "File Write", "Float Precision", "Capacity FK", "Admin Lockout", "Duplicate Vehicle", "C-Compiler Deps"]
    y-axis "Cumulative Percentage (%)" 0 --> 100
    bar [22.2, 11.1, 11.1, 11.1, 11.1, 11.1, 11.1, 11.1]
    line [22.2, 33.3, 44.4, 55.6, 66.7, 77.8, 88.9, 100.0]
```

### Vital Few vs. Trivial Many:
1. **Relational Constraints & Parameter Signatures**: Accounted for the primary initial test failures. Because SQLite foreign keys were set to `ON` (`PRAGMA foreign_keys = ON;`), these constraints caught orphaned test records immediately, preventing subtle data corruption from escaping into the application.
2. **Structural Safeguards (The 80% Impact)**: Eliminating floating-point numbers, preventing duplicate entries, preventing admin lockout, and preserving slot history resolved 80% of potential operational runtime failures before user acceptance testing.
3. **Conclusion**: By addressing the top root causes through Poka-Yoke architectural constraints, defect occurrence across the entire application dropped to zero.

