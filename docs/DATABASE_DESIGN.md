# Database Design & Schema Dictionary
## ParkSmart — Smart Parking Management System
**Engine:** SQLite 3 | **Journal Mode:** WAL (Write-Ahead Logging) | **Integrity:** Strict Foreign Keys

---

## 1. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    ROLES ||--o{ USERS : "assigned to"
    USERS ||--o{ PARKING_RECORDS : "registers entry"
    USERS ||--o{ PARKING_RECORDS : "registers exit"
    USERS ||--o{ SLOT_PRICING_HISTORY : "authorizes rate change"
    USERS ||--o{ AUDIT_LOGS : "performs action"
    USERS ||--o{ BUG_REPORTS : "reports defect"
    USERS ||--o{ BUG_REPORTS : "assigned to"
    PARKING_SLOTS ||--o{ PARKING_RECORDS : "allocates"
    PARKING_SLOTS ||--o{ SLOT_PRICING_HISTORY : "tracks rates"

    ROLES {
        int role_id PK
        text role_name UK
        text description
    }

    USERS {
        int user_id PK
        text username UK
        text password_hash
        text salt
        text full_name
        int role_id FK
        int is_active
        text created_at
        text updated_at
    }

    PARKING_SLOTS {
        text slot_id PK
        int slot_number UK
        text category
        real base_hourly_rate
        text status
        int is_enabled
        text updated_at
    }

    PRICING_POLICIES {
        int policy_id PK
        text policy_name
        text vehicle_type UK
        real multiplier
        int is_active
    }

    PARKING_RECORDS {
        int record_id PK
        text vehicle_number
        text vehicle_type
        text customer_name
        text customer_phone
        text slot_id FK
        text entry_time
        text exit_time
        int entry_by_user_id FK
        int exit_by_user_id FK
        real hourly_rate_applied
        int total_duration_minutes
        real total_amount
        text payment_status
        text receipt_number UK
        text notes
        int is_active
    }

    SLOT_PRICING_HISTORY {
        int history_id PK
        text slot_id FK
        real old_rate
        real new_rate
        int changed_by_user_id FK
        text changed_at
        text reason
    }

    BUG_REPORTS {
        text bug_id PK
        text title
        text description
        text steps_to_reproduce
        text expected_result
        text actual_result
        text severity
        text priority
        int reported_by_user_id FK
        int assigned_to_user_id FK
        text status
        text resolution_notes
        text reported_at
        text resolved_at
    }

    AUDIT_LOGS {
        int log_id PK
        text timestamp
        int user_id FK
        text username
        text action
        text module
        text details
        text ip_or_host
    }

    SYSTEM_SETTINGS {
        text setting_key PK
        text setting_value
        text description
        text updated_at
    }

    SCHEMA_VERSION {
        int version PK
        text applied_at
    }
```

---

## 2. Table Specifications & Constraints

### 2.1 `roles`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `role_id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique role identifier |
| `role_name` | TEXT | UNIQUE, NOT NULL | Role name (`Admin`, `Attendant`) |
| `description` | TEXT | NULLABLE | Description of permissions |

### 2.2 `users`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `user_id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique user identifier |
| `username` | TEXT | UNIQUE, NOT NULL | Alphanumeric login identifier |
| `password_hash` | TEXT | NOT NULL | PBKDF2-HMAC-SHA256 digest |
| `salt` | TEXT | NOT NULL | Cryptographic random salt |
| `full_name` | TEXT | NOT NULL | Display name |
| `role_id` | INTEGER | FK `roles(role_id)` ON DELETE RESTRICT | Assigned role |
| `is_active` | INTEGER | DEFAULT 1, CHECK(is_active IN (0, 1)) | Account status flag |
| `created_at` | TEXT | NOT NULL | Account creation ISO timestamp |
| `updated_at` | TEXT | NOT NULL | Last update timestamp |

### 2.3 `parking_slots`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `slot_id` | TEXT | PRIMARY KEY | Formatted identifier (e.g. `P001`) |
| `slot_number` | INTEGER | UNIQUE, NOT NULL | Numeric sequence (1, 2, ...) |
| `category` | TEXT | CHECK(category IN ('Standard', 'Premium', 'VIP', 'Disabled/EV')) | Tier classification |
| `base_hourly_rate` | REAL | CHECK(base_hourly_rate >= 0.0) | Default hourly tariff |
| `status` | TEXT | CHECK(status IN ('Available', 'Occupied', 'Reserved', 'Maintenance')) | Live slot occupancy |
| `is_enabled` | INTEGER | DEFAULT 1, CHECK(is_enabled IN (0, 1)) | Operational status |
| `updated_at` | TEXT | NOT NULL | Last status update timestamp |

### 2.4 `parking_records`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `record_id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique session identifier |
| `vehicle_number` | TEXT | NOT NULL | Uppercase license plate |
| `vehicle_type` | TEXT | NOT NULL | `Car`, `Bike`, `Scooter`, `Other` |
| `customer_name` | TEXT | NULLABLE | Customer name |
| `customer_phone` | TEXT | NULLABLE | Contact telephone |
| `slot_id` | TEXT | FK `parking_slots(slot_id)` ON DELETE RESTRICT | Allocated slot |
| `entry_time` | TEXT | NOT NULL | Vehicle check-in timestamp |
| `exit_time` | TEXT | NULLABLE | Vehicle check-out timestamp |
| `entry_by_user_id` | INTEGER | FK `users(user_id)` ON DELETE RESTRICT | Inbound attendant ID |
| `exit_by_user_id` | INTEGER | FK `users(user_id)` ON DELETE RESTRICT | Outbound cashier ID |
| `hourly_rate_applied` | REAL | CHECK(hourly_rate_applied >= 0.0) | Frozen rate snapshot |
| `total_duration_minutes` | INTEGER | CHECK(total_duration_minutes IS NULL OR >= 0) | Elapsed parking minutes |
| `total_amount` | REAL | CHECK(total_amount IS NULL OR >= 0.0) | Total charged fee |
| `payment_status` | TEXT | CHECK(payment_status IN ('Pending', 'Paid', 'Waived')) | Financial status |
| `receipt_number` | TEXT | UNIQUE | Official receipt identifier |

---

## 3. Database Indexes

To maintain instant query performance even with thousands of parking transactions, dedicated B-Tree indexes are created:

1. `idx_records_vehicle ON parking_records(vehicle_number)`: Enables instant vehicle checkout lookups.
2. `idx_records_slot ON parking_records(slot_id)`: Prevents duplicate slot assignments.
3. `idx_records_active ON parking_records(is_active)`: Accelerates dashboard active slot counts.
4. `idx_records_entry ON parking_records(entry_time)`: Optimizes daily and weekly revenue trend queries.
5. `idx_audit_time ON audit_logs(timestamp)`: Accelerates audit log history rendering.
6. `idx_bugs_status ON bug_reports(status)`: Optimizes TQM defect tracker filtering.

