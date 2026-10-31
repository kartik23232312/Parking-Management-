# Critical To Quality (CTQ) Tree
## ParkSmart — TQM Quality Goal Q09: Reduce Bugs
**Course:** BBAT104 | **Focus:** Translating Stakeholder Needs to Measurable Quality Metrics

---

## 1. CTQ Tree Diagram

```mermaid
flowchart TD
    Need["Stakeholder Needs\n(Reliable, Modern, Error-Free Parking)"]

    QD1["Quality Driver 1:\nSystem Reliability & Bug Prevention"]
    QD2["Quality Driver 2:\nBilling & Financial Integrity"]
    QD3["Quality Driver 3:\nOperational Speed & Efficiency"]
    QD4["Quality Driver 4:\nSecurity & Accountability"]

    CTQ1["CTQ 1.1: Automated test suite pass rate = 100%"]
    CTQ2["CTQ 1.2: Unhandled runtime exceptions = 0"]
    CTQ3["CTQ 1.3: Active duplicate vehicle entries = 0"]

    CTQ4["CTQ 2.1: Floating-point rounding errors = 0 (Decimal)"]
    CTQ5["CTQ 2.2: Historical fee modification on rate change = 0%"]
    CTQ6["CTQ 2.3: Grace period enforcement error rate = 0%"]

    CTQ7["CTQ 3.1: Vehicle check-in transaction time < 5 seconds"]
    CTQ8["CTQ 3.2: Vehicle checkout search response time < 500 ms"]
    CTQ9["CTQ 3.3: Dynamic capacity expansion completion < 1 second"]

    CTQ10["CTQ 4.1: Plaintext passwords stored in database = 0"]
    CTQ11["CTQ 4.2: Unauthorized administrative operations allowed = 0"]
    CTQ12["CTQ 4.3: Administrative actions audited = 100%"]

    Need --> QD1
    Need --> QD2
    Need --> QD3
    Need --> QD4

    QD1 --> CTQ1
    QD1 --> CTQ2
    QD1 --> CTQ3

    QD2 --> CTQ4
    QD2 --> CTQ5
    QD2 --> CTQ6

    QD3 --> CTQ7
    QD3 --> CTQ8
    QD3 --> CTQ9

    QD4 --> CTQ10
    QD4 --> CTQ11
    QD4 --> CTQ12
```

---

## 2. CTQ Measurement & Target Specifications

| Customer Need | Quality Driver | Measurable CTQ Metric | Target Specification | Actual Achieved Level | Verification Evidence |
|---|---|---|:---:|:---:|---|
| **Zero Software Crashes** | Defect Prevention | Automated Unit & Integration Test Pass Rate | 100% | **100% (63 / 63)** | `tests/` regression suite |
| **Accurate Customer Invoices** | Financial Precision | Discrepancy between calculated fee and expected fee | 0.00 ₹ | **0.00 ₹** | `tests/test_pricing.py` (Decimal precision) |
| **Tamper-Proof Audit History** | Historical Preservation | Historical receipts altered when future slot rate changes | 0 | **0** | Snapshot hourly rate in `parking_records` |
| **No Double Booking** | Relational Integrity | Occurrences of 2 active vehicles in 1 slot | 0 | **0** | Slot status check + `DuplicateVehicleError` |
| **Data Protection** | Cryptographic Security | Plaintext passwords in database or logs | 0 | **0** | PBKDF2 with unique salts + log redaction |
| **Zero Admin Lockout** | High Availability | System lockout occurrences when deactivating accounts | 0 | **0** | `toggle_status` active admin check |
| **Fast Checkout** | User Ergonomics | Time required to look up vehicle and generate receipt | < 3 seconds | **< 1 second** | Indexed SQLite queries |

