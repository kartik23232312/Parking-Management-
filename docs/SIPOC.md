# SIPOC Diagram & Analysis
## ParkSmart — Smart Parking Management System
**Total Quality Management Analysis (BBAT104)**  
**Scope:** End-to-End Vehicle Parking Life Cycle

---

## 1. High-Level SIPOC Table

| Suppliers (S) | Inputs (I) | Process (P) | Outputs (O) | Customers (C) |
|---|---|---|---|---|
| **Vehicle Drivers / Customers** | Vehicle (Car, Bike, Scooter), License Plate, Customer Name & Phone Number | **1. Vehicle Check-In:** Validate plate, allocate available slot, snapshot base hourly rate. | Parking Slot Assignment, Active Parking Record, Allocated Physical Bay | **Vehicle Drivers / Parking Customers** |
| **Parking Facility Attendants** | Check-in timestamp, vehicle type classification, attendant credentials | **2. Vehicle Occupancy:** Track elapsed duration, update live occupancy metrics on dashboard. | Live Occupancy Visualization, Status Badges (`🟢 Available`, `🔴 Occupied`) | **Parking Facility Attendants** |
| **Facility Management / Admin** | Slot capacity configuration, custom tier tariffs (Standard, Premium, VIP), grace period rules | **3. Vehicle Checkout:** Look up active record, compute duration, calculate bill via Decimal arithmetic. | Duration Breakdown, Chargeable Hours, Total Amount Due | **Parking Facility Management / Owners** |
| **Hardware & Operating System** | System clock, desktop keyboard, mouse, Windows OS display | **4. Payment & Receipting:** Record cashier payment, release slot to `Available`, generate receipt. | Official Monospaced Thermal Receipt (`REC-YYYYMMDD-XXXX`), Slot Release | **Auditors & Accounting Department** |
| **Software Developers / QA** | Bug reports, reproduction steps, automated test fixtures | **5. TQM Defect Tracking:** Capture defects, analyze Pareto frequencies, apply corrective code actions. | Defect Log, Root Cause Resolution, Audit Trail Log | **Executive Board / University Evaluators** |

---

## 2. Process Flow Breakdown (Step-by-Step)

```mermaid
flowchart LR
    S["Suppliers\n(Drivers, Attendants, Admin)"] --> I["Inputs\n(Plate No, Tariffs, Slot ID)"]
    I --> P1["1. Validate & Register Entry"]
    P1 --> P2["2. Monitor Active Occupancy"]
    P2 --> P3["3. Calculate Decimal Charges"]
    P3 --> P4["4. Release Slot & Print Receipt"]
    P4 --> O["Outputs\n(Receipts, Free Slots, Reports)"]
    O --> C["Customers\n(Drivers, Owners, Auditors)"]
```

### Quality Checkpoints Across the Process:
1. **At Step 1 (Entry)**: Input validation shield checks plate regex, blocks duplicate active registrations, and ensures the chosen slot is enabled and available.
2. **At Step 3 (Billing)**: Decimal computation ensures financial precision, applies the 15-minute grace period if applicable, and applies vehicle multipliers.
3. **At Step 4 (Release)**: Slot status atomicity ensures that the bay is immediately available for subsequent vehicles without race conditions.

