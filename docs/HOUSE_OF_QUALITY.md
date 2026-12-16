# House of Quality (HOQ / QFD Matrix)
## ParkSmart — Smart Parking Management System
**Course:** BBAT104 — Total Quality Management | **Quality Goal:** Q09 — Reduce Bugs  
**Excel Deliverable:** [`docs/tqm_deliverables/ParkSmart_House_of_Quality.xlsx`](tqm_deliverables/ParkSmart_House_of_Quality.xlsx)

---

## 1. Overview & QFD Structure

The **House of Quality (Quality Function Deployment)** translates the **Voice of Customer (WHATs)** from our Stakeholder Analysis into prioritized **Engineering Characteristics (HOWs)**, maps technical roof synergies, and benchmarks ParkSmart against alternative parking workflows.

**Relationship Scoring Scale:**
- **9** = Strong Direct Relationship (●)
- **3** = Moderate Relationship (○)
- **1** = Weak Relationship (△)
- **0** = No Direct Relationship

**Roof Correlation Scale (HOW vs HOW):**
- **++** = Strong Positive Synergy
- **+** = Positive Complementary Synergy

---

## 2. Engineering Characteristics (HOWs) & Priority Ranking

| Code | Engineering Characteristic | Absolute Technical Score | Relative Weight % | Priority Rank | Target Specification | Achieved Value |
|---|---|:---:|:---:|:---:|---|---|
| **H07** | Automated Unittest Suite (71 Tests) | **324** | 21.4% | **#1** | 100% pass rate | **71 / 71 passing (100%)** |
| **H03** | SQLite FK, CHECK & WAL | **226** | 14.9% | **#2** | 100% FK + WAL | **PRAGMA foreign_keys=ON & WAL** |
| **H09** | Responsive Website + Home Screen | **174** | 11.5% | **#3** | 0 clipped/low-contrast UI | **Home + Light/Dark Web UI** |
| **H06** | Poka-Yoke Input Validators | **168** | 11.1% | **#4** | 100% boundary checks | **Regex + Decimal validators** |
| **H08** | TQM Q09 Defect Tracker | **128** | 8.5% | **#5 (tied)** | Full lifecycle audit | **SQLite bug register + CSV export** |
| **H10** | Pure-Python WSGI & Cloud Config | **128** | 8.5% | **#5 (tied)** | Cloud + Local ready | **WSGI + Render/Railway/Docker** |
| **H04** | Backend RBAC Guards | **119** | 7.9% | **#7** | 0 privilege bypasses | **Service & API 403 enforcement** |
| **H02** | PBKDF2 & Signed Cookie Security | **94** | 6.2% | **#8** | 100k PBKDF2 + HMAC | **PBKDF2 + HttpOnly HMAC cookies** |
| **H01** | Decimal Billing Engine | **82** | 5.4% | **#9** | 0.00 INR rounding error | **`Decimal` `ROUND_HALF_UP`** |
| **H05** | Safe Capacity Guard | **70** | 4.6% | **#10** | 0 lost occupied/history slots | **Occupancy check + soft retirement** |

---

## 3. Customer Requirements (WHATs) & Competitive Benchmark

| Req ID | Customer Requirement (WHATs) | Importance (1–5) | Rel. Wt % | ParkSmart (Us) | Manual Paper Register | Legacy Fixed App |
|---|---|:---:|:---:|:---:|:---:|:---:|
| **CR-01** | Exact billing & grace period with zero rounding errors | 5 | 11.4% | **5** | 2 | 3 |
| **CR-02** | Zero double-booking or orphaned vehicle records | 5 | 11.4% | **5** | 1 | 3 |
| **CR-03** | Dynamic slot capacity expansion & safe reduction | 4 | 9.1% | **5** | 2 | 1 |
| **CR-04** | Secure password storage & role-based staff access | 5 | 11.4% | **5** | 1 | 2 |
| **CR-05** | Browser / live website access & cloud deployability | 4 | 9.1% | **5** | 1 | 1 |
| **CR-06** | Fast entry/exit search & printable official receipts | 4 | 9.1% | **5** | 2 | 3 |
| **CR-07** | Accessible Dark/Light UI without clipped dialogs | 4 | 9.1% | **5** | 2 | 2 |
| **CR-08** | Proactive bug logging & defect reduction (Q09) | 5 | 11.4% | **5** | 1 | 2 |
| **CR-09** | Audit trail & 1-click CSV financial analytics | 4 | 9.1% | **5** | 1 | 2 |
| **CR-10** | Reliable zero-C-compile setup on Windows & Cloud | 4 | 9.1% | **5** | 4 | 2 |
| **AVG** | **Overall Competitive Benchmark Score** | — | **100.0%** | **5.0 / 5.0** | **1.7 / 5.0** | **2.1 / 5.0** |

---

## 4. Key Roof Synergies (HOW vs HOW)

```mermaid
flowchart LR
    H01["H01: Decimal Engine"] -->|"++"| H07["H07: 71 Automated Tests"]
    H03["H03: SQLite FK + WAL"] -->|"++"| H05["H05: Safe Capacity Guard"]
    H03 -->|"++"| H07
    H06["H06: Poka-Yoke Validators"] -->|"++"| H07
    H02["H02: PBKDF2 + Cookie Auth"] -->|"++"| H04["H04: Backend RBAC"]
    H09["H09: Responsive Website + Home"] -->|"++"| H10["H10: Pure-Python WSGI Cloud"]
    H07 -->|"++"| H08["H08: Q09 Bug Tracker"]
```

All calculations (`SUMPRODUCT`, `RANK`, relative weights, and benchmark averages) are implemented with live Excel formulas in [`docs/tqm_deliverables/ParkSmart_House_of_Quality.xlsx`](tqm_deliverables/ParkSmart_House_of_Quality.xlsx).
