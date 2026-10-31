# Software Requirements Specification (SRS)
## ParkSmart — Smart Parking Management System
**Course:** BBAT104 — Total Quality Management (TQM)  
**Quality Goal:** Q09 — Reduce Bugs  
**Version:** 1.0.0 (Production Release)  
**Platform:** Windows 10 / Windows 11 (AMD64)  
**Date:** October 2026  

---

## 1. Introduction

### 1.1 Purpose
This document specifies the software requirements for **ParkSmart**, an enterprise-grade desktop parking management system engineered with rigorous Total Quality Management (TQM) quality controls under quality goal **Q09 — Reduce Bugs**. The system automates vehicle entry, parking slot allocation, dynamic capacity scaling, multi-tier pricing, automated checkout billing, staff account management, and bug tracking.

### 1.2 Scope
ParkSmart manages commercial parking facilities. It provides role-based user interfaces for System Administrators and Parking Attendants, backed by a normalized SQLite database with ACID transaction compliance, foreign-key integrity, and diagnostic rotating audit trails.

### 1.3 Quality Objective (Q09 — Reduce Bugs)
The fundamental engineering objective is the systematic reduction of software defects through:
1. **Input Validation Shielding**: Preventing malformed or out-of-boundary data from entering business logic.
2. **Relational Database Integrity Constraints**: Foreign keys, CHECK constraints, and NOT NULL rules enforcing data correctness at the storage level.
3. **Cryptographic Protection**: Salting and PBKDF2 hashing preventing credential theft or plaintext leakage.
4. **Automated Unit & Integration Testing**: 63 automated tests verifying boundary conditions, pricing precision, and race conditions.
5. **Integrated Defect Tracker**: An internal TQM bug capture and resolution module.

---

## 2. Overall Description

### 2.1 Product Perspective
ParkSmart is a self-contained desktop application built on Python 3 and CustomTkinter. It requires no external cloud servers or heavyweight database daemons, ensuring zero network latency and maximum offline reliability.

### 2.2 User Roles & Personas
- **System Administrator (Admin)**: Full administrative access. Configures total slot capacity, customizes individual slot rates, creates/deactivates employee accounts, inspects audit logs, manages reported defects, and exports financial reports.
- **Parking Attendant (Employee)**: Operational access. Registers vehicle entries, searches active vehicles, executes checkouts, generates official receipts, and reports software defects. Restricted from altering pricing, capacities, or accounts.

---

## 3. Specific Functional Requirements

### 3.1 Authentication & Session Management
- **FR-AUTH-01**: The system must detect first-run launches and display a secure setup wizard to create the initial Administrator account.
- **FR-AUTH-02**: Passwords must be hashed using PBKDF2-HMAC-SHA256 with 100,000 iterations and a cryptographically secure 16-byte random salt.
- **FR-AUTH-03**: The system must reject passwords shorter than 6 characters or lacking both letters and digits.
- **FR-AUTH-04**: An Administrator cannot deactivate their own account if it is the only active Administrator account in the system.
- **FR-AUTH-05**: Every successful login, blocked login, failed password attempt, and logout must be recorded in the audit trail.

### 3.2 Dynamic Slot Capacity Management
- **FR-CAP-01**: Total parking capacity must not be fixed. The Administrator can adjust capacity dynamically between 1 and 500 slots.
- **FR-CAP-02**: Capacity expansion must automatically generate sequential slot IDs (`P021`, `P022`, ...) with standard default pricing.
- **FR-CAP-03**: Capacity reduction must safely verify that no candidate slot for decommissioning is currently occupied or reserved.
- **FR-CAP-04**: Historical parking records must never be deleted when reducing capacity; slots with past transactions are deactivated (`is_enabled = 0`, `status = 'Maintenance'`) rather than deleted.

### 3.3 Individual Slot Pricing & Multi-Tier Billing
- **FR-PRICE-01**: Admin can configure the hourly base rate and category (`Standard`, `Premium`, `VIP`, `Disabled/EV`) for every individual slot.
- **FR-PRICE-02**: Monetary calculations must be computed using Python's standard-library `Decimal` module to prevent IEEE-754 floating-point inaccuracies.
- **FR-PRICE-03**: Free grace period rule: Vehicles checking out within the grace period (default 15 minutes) are charged ₹0.00.
- **FR-PRICE-04**: Standard billing increments by hourly intervals rounded up to the nearest full hour.
- **FR-PRICE-05**: Vehicle type multipliers apply: Car (1.0x), Bike (0.5x), Scooter (0.5x), Other (1.5x).
- **FR-PRICE-06**: Minimum charge rule: If calculated fee is less than minimum charge (default ₹20.00), the minimum fee applies.
- **FR-PRICE-07**: The applicable rate snapshot must be saved with each entry record and preserved permanently.

### 3.4 Vehicle Entry & Exit Operations
- **FR-OPS-01**: Vehicle registration numbers must be validated and converted to uppercase.
- **FR-OPS-02**: The system must prevent duplicate active entries for the same vehicle.
- **FR-OPS-03**: The system must prevent assigning an occupied or disabled slot.
- **FR-OPS-04**: Checkout must release the slot back to `Available` and generate a unique receipt number (`REC-YYYYMMDD-XXXX`).
- **FR-OPS-05**: A formatted, monospaced thermal receipt must be generated for each completed transaction.

### 3.5 TQM Q09 Defect Tracking
- **FR-BUG-01**: The system must provide a dedicated bug tracker storing Bug ID, Title, Description, Reproduction Steps, Expected Result, Actual Result, Severity, Priority, Status, and Resolution Notes.
- **FR-BUG-02**: Severity levels must be constrained to `Low`, `Medium`, `High`, `Critical`.
- **FR-BUG-03**: Status lifecycle must support `Open`, `In Progress`, `Resolved`, `Closed`, `Reopened`.
- **FR-BUG-04**: Defect statistics must be aggregated for Pareto defect analysis.
- **FR-BUG-05**: Defect logs must be exportable to CSV.

---

## 4. Non-Functional Requirements

### 4.1 Reliability & Data Integrity (TQM Q09)
- All database modifications must execute within atomic transactions with rollback on failure.
- Foreign keys (`PRAGMA foreign_keys = ON;`) and check constraints must be strictly enforced.
- Rotating log files (`logs/parksmart.log`) must record operational events up to 5 MB with 5 backup archives.

### 4.2 Usability & Modern UI
- Clean, responsive desktop layout utilizing CustomTkinter with Dark and Light mode themes.
- Theme switch must be persistent in SQLite `system_settings`.
- Native Canvas vector charts (`DonutChart`, `BarChart`) providing instant rendering with zero C-extension dependencies.

### 4.3 Maintainability & Code Quality
- Strict modular separation: `config/`, `database/`, `models/`, `services/`, `ui/`, `utils/`, and `tests/`.
- No business logic inside presentation components.

