"""
ParkSmart — Data Access Repositories
===================================
100% Parameterized queries for SQL injection immunity, transaction integrity,
and clean separation of SQL from domain business logic.
"""

import sqlite3
from typing import List, Optional, Dict, Any
from models.user import User, Role
from models.floor import Floor
from models.parking_slot import ParkingSlot
from models.vehicle_record import ParkingRecord
from models.bug_report import BugReport
from utils.helpers import now_iso
from utils.logger import log_info, log_error


# ==============================================================================
# USER REPOSITORY
# ==============================================================================
class UserRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_by_username(self, username: str) -> Optional[User]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT u.user_id, u.username, u.password_hash, u.salt, u.full_name,
                      u.role_id, r.role_name, u.is_active, u.created_at, u.updated_at
               FROM users u
               JOIN roles r ON u.role_id = r.role_id
               WHERE LOWER(u.username) = LOWER(?);""",
            (username.strip(),)
        )
        row = cur.fetchone()
        if not row:
            return None
        return User(
            user_id=row["user_id"],
            username=row["username"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            full_name=row["full_name"],
            role_id=row["role_id"],
            role_name=row["role_name"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def get_by_id(self, user_id: int) -> Optional[User]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT u.user_id, u.username, u.password_hash, u.salt, u.full_name,
                      u.role_id, r.role_name, u.is_active, u.created_at, u.updated_at
               FROM users u
               JOIN roles r ON u.role_id = r.role_id
               WHERE u.user_id = ?;""",
            (user_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        return User(
            user_id=row["user_id"],
            username=row["username"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            full_name=row["full_name"],
            role_id=row["role_id"],
            role_name=row["role_name"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def create(self, username: str, password_hash: str, salt: str, full_name: str, role_id: int) -> int:
        cur = self.conn.cursor()
        now = now_iso()
        cur.execute(
            """INSERT INTO users (username, password_hash, salt, full_name, role_id, is_active, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, 1, ?, ?);""",
            (username.strip(), password_hash, salt, full_name.strip(), role_id, now, now)
        )
        return cur.lastrowid

    def update_password(self, user_id: int, password_hash: str, salt: str):
        cur = self.conn.cursor()
        cur.execute(
            """UPDATE users SET password_hash = ?, salt = ?, updated_at = ? WHERE user_id = ?;""",
            (password_hash, salt, now_iso(), user_id)
        )

    def set_active_status(self, user_id: int, is_active: bool):
        cur = self.conn.cursor()
        cur.execute(
            """UPDATE users SET is_active = ?, updated_at = ? WHERE user_id = ?;""",
            (1 if is_active else 0, now_iso(), user_id)
        )

    def list_all(self) -> List[User]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT u.user_id, u.username, u.password_hash, u.salt, u.full_name,
                      u.role_id, r.role_name, u.is_active, u.created_at, u.updated_at
               FROM users u
               JOIN roles r ON u.role_id = r.role_id
               ORDER BY u.role_id ASC, u.username ASC;"""
        )
        users = []
        for row in cur.fetchall():
            users.append(User(
                user_id=row["user_id"],
                username=row["username"],
                password_hash=row["password_hash"],
                salt=row["salt"],
                full_name=row["full_name"],
                role_id=row["role_id"],
                role_name=row["role_name"],
                is_active=bool(row["is_active"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            ))
        return users

    def count_active_admins(self) -> int:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT COUNT(*) FROM users u
               JOIN roles r ON u.role_id = r.role_id
               WHERE LOWER(r.role_name) = 'admin' AND u.is_active = 1;"""
        )
        return cur.fetchone()[0]


# ==============================================================================
# FLOOR REPOSITORY (MULTI-FLOOR BUILDING SUPPORT)
# ==============================================================================
class FloorRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @staticmethod
    def _map_row(row: sqlite3.Row) -> Floor:
        return Floor(
            floor_id=row["floor_id"],
            floor_code=row["floor_code"],
            floor_name=row["floor_name"],
            floor_number=row["floor_number"],
            description=row["description"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
        )

    def list_all(self, active_only: bool = False) -> List[Floor]:
        cur = self.conn.cursor()
        sql = "SELECT * FROM floors"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY floor_number ASC, floor_id ASC;"
        cur.execute(sql)
        return [self._map_row(r) for r in cur.fetchall()]

    def list_with_stats(self) -> List[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT f.floor_id, f.floor_code, f.floor_name, f.floor_number,
                      f.description, f.is_active, f.created_at,
                      SUM(CASE WHEN s.is_enabled = 1 THEN 1 ELSE 0 END) AS total_slots,
                      SUM(CASE WHEN s.is_enabled = 1 AND s.status = 'Available' THEN 1 ELSE 0 END) AS available_slots,
                      SUM(CASE WHEN s.is_enabled = 1 AND s.status = 'Occupied' THEN 1 ELSE 0 END) AS occupied_slots,
                      SUM(CASE WHEN s.is_enabled = 1 AND s.status = 'Reserved' THEN 1 ELSE 0 END) AS reserved_slots,
                      SUM(CASE WHEN s.is_enabled = 1 AND s.status = 'Maintenance' THEN 1 ELSE 0 END) AS maintenance_slots
               FROM floors f
               LEFT JOIN parking_slots s ON s.floor_id = f.floor_id
               GROUP BY f.floor_id
               ORDER BY f.floor_number ASC, f.floor_id ASC;"""
        )
        rows = []
        for r in cur.fetchall():
            d = dict(r)
            for k in ("total_slots", "available_slots", "occupied_slots", "reserved_slots", "maintenance_slots"):
                d[k] = d[k] or 0
            d["is_active"] = bool(d["is_active"])
            rows.append(d)
        return rows

    def get_by_id(self, floor_id: int) -> Optional[Floor]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM floors WHERE floor_id = ?;", (floor_id,))
        row = cur.fetchone()
        return self._map_row(row) if row else None

    def get_by_code(self, floor_code: str) -> Optional[Floor]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM floors WHERE UPPER(floor_code) = UPPER(?);", (floor_code.strip(),))
        row = cur.fetchone()
        return self._map_row(row) if row else None

    def create(self, floor_code: str, floor_name: str, floor_number: int, description: Optional[str] = None) -> int:
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO floors (floor_code, floor_name, floor_number, description, is_active, created_at)
               VALUES (?, ?, ?, ?, 1, ?);""",
            (floor_code.strip().upper(), floor_name.strip(), int(floor_number), description, now_iso()),
        )
        return cur.lastrowid

    def update(self, floor_id: int, floor_name: str, description: Optional[str], is_active: bool):
        cur = self.conn.cursor()
        cur.execute(
            """UPDATE floors SET floor_name = ?, description = ?, is_active = ? WHERE floor_id = ?;""",
            (floor_name.strip(), description, 1 if is_active else 0, floor_id),
        )


# ==============================================================================
# PARKING SLOT REPOSITORY
# ==============================================================================
class SlotRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @staticmethod
    def _map_slot(row: sqlite3.Row) -> ParkingSlot:
        keys = row.keys()
        return ParkingSlot(
            slot_id=row["slot_id"],
            slot_number=row["slot_number"],
            category=row["category"],
            base_hourly_rate=row["base_hourly_rate"],
            status=row["status"],
            is_enabled=bool(row["is_enabled"]),
            updated_at=row["updated_at"],
            floor_id=row["floor_id"] if "floor_id" in keys and row["floor_id"] is not None else 1,
            floor_code=row["floor_code"] if "floor_code" in keys else None,
            floor_name=row["floor_name"] if "floor_name" in keys else None,
        )

    def get_by_id(self, slot_id: str) -> Optional[ParkingSlot]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT s.slot_id, s.slot_number, s.floor_id, s.category, s.base_hourly_rate,
                      s.status, s.is_enabled, s.updated_at,
                      f.floor_code, f.floor_name
               FROM parking_slots s
               LEFT JOIN floors f ON s.floor_id = f.floor_id
               WHERE s.slot_id = ?;""",
            (slot_id.strip(),)
        )
        row = cur.fetchone()
        return self._map_slot(row) if row else None

    def list_all(self, floor_id: Optional[int] = None) -> List[ParkingSlot]:
        cur = self.conn.cursor()
        sql = """SELECT s.slot_id, s.slot_number, s.floor_id, s.category, s.base_hourly_rate,
                        s.status, s.is_enabled, s.updated_at,
                        f.floor_code, f.floor_name
                 FROM parking_slots s
                 LEFT JOIN floors f ON s.floor_id = f.floor_id"""
        params = []
        if floor_id is not None:
            sql += " WHERE s.floor_id = ?"
            params.append(floor_id)
        sql += " ORDER BY COALESCE(f.floor_number, 0) ASC, s.slot_number ASC;"
        cur.execute(sql, tuple(params))
        return [self._map_slot(r) for r in cur.fetchall()]

    def list_available(self, floor_id: Optional[int] = None) -> List[ParkingSlot]:
        cur = self.conn.cursor()
        sql = """SELECT s.slot_id, s.slot_number, s.floor_id, s.category, s.base_hourly_rate,
                        s.status, s.is_enabled, s.updated_at,
                        f.floor_code, f.floor_name
                 FROM parking_slots s
                 LEFT JOIN floors f ON s.floor_id = f.floor_id
                 WHERE s.status = 'Available' AND s.is_enabled = 1
                   AND COALESCE(f.is_active, 1) = 1"""
        params = []
        if floor_id is not None:
            sql += " AND s.floor_id = ?"
            params.append(floor_id)
        sql += " ORDER BY COALESCE(f.floor_number, 0) ASC, s.slot_number ASC;"
        cur.execute(sql, tuple(params))
        return [self._map_slot(r) for r in cur.fetchall()]

    def count_by_status(self) -> Dict[str, int]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT status, COUNT(*) as cnt FROM parking_slots WHERE is_enabled = 1 GROUP BY status;"""
        )
        counts = {"Available": 0, "Occupied": 0, "Reserved": 0, "Maintenance": 0}
        for row in cur.fetchall():
            counts[row["status"]] = row["cnt"]
        
        # Disabled slots count as Maintenance/Disabled
        cur.execute("SELECT COUNT(*) FROM parking_slots WHERE is_enabled = 0;")
        counts["Disabled"] = cur.fetchone()[0]
        return counts

    def update_status(self, slot_id: str, new_status: str):
        cur = self.conn.cursor()
        cur.execute(
            """UPDATE parking_slots SET status = ?, updated_at = ? WHERE slot_id = ?;""",
            (new_status, now_iso(), slot_id.strip())
        )

    def update_rate(self, slot_id: str, new_rate: float, category: str, changed_by_user_id: int, reason: str):
        cur = self.conn.cursor()
        # Retrieve old rate
        cur.execute("SELECT base_hourly_rate FROM parking_slots WHERE slot_id = ?;", (slot_id,))
        row = cur.fetchone()
        old_rate = row["base_hourly_rate"] if row else 0.0

        now = now_iso()
        # Update slot
        cur.execute(
            """UPDATE parking_slots SET base_hourly_rate = ?, category = ?, updated_at = ?
               WHERE slot_id = ?;""",
            (new_rate, category, now, slot_id)
        )
        # Log to audit history
        cur.execute(
            """INSERT INTO slot_pricing_history (slot_id, old_rate, new_rate, changed_by_user_id, changed_at, reason)
               VALUES (?, ?, ?, ?, ?, ?);""",
            (slot_id, old_rate, new_rate, changed_by_user_id, now, reason or "Administrative update")
        )

    def add_slot(self, slot_id: str, slot_number: int, category: str, rate: float, floor_id: int = 1):
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO parking_slots (slot_id, slot_number, floor_id, category, base_hourly_rate, status, is_enabled, updated_at)
               VALUES (?, ?, ?, ?, ?, 'Available', 1, ?);""",
            (slot_id, slot_number, floor_id, category, rate, now_iso())
        )

    def delete_slot(self, slot_id: str):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM parking_slots WHERE slot_id = ?;", (slot_id,))

    def get_max_slot_number(self) -> int:
        cur = self.conn.cursor()
        cur.execute("SELECT MAX(slot_number) FROM parking_slots;")
        row = cur.fetchone()
        return row[0] if row and row[0] is not None else 0


# ==============================================================================
# PARKING RECORD REPOSITORY
# ==============================================================================
class ParkingRecordRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_active_by_vehicle(self, vehicle_number: str) -> Optional[ParkingRecord]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT r.*, u1.username as entry_by_username, u2.username as exit_by_username,
                      f.floor_name as floor_name
               FROM parking_records r
               LEFT JOIN users u1 ON r.entry_by_user_id = u1.user_id
               LEFT JOIN users u2 ON r.exit_by_user_id = u2.user_id
               LEFT JOIN parking_slots s ON r.slot_id = s.slot_id
               LEFT JOIN floors f ON s.floor_id = f.floor_id
               WHERE UPPER(r.vehicle_number) = UPPER(?) AND r.is_active = 1 AND r.exit_time IS NULL;""",
            (vehicle_number.strip(),)
        )
        row = cur.fetchone()
        if not row:
            return None
        return self._map_row_to_record(row)

    def get_active_by_slot(self, slot_id: str) -> Optional[ParkingRecord]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT r.*, u1.username as entry_by_username, u2.username as exit_by_username,
                      f.floor_name as floor_name
               FROM parking_records r
               LEFT JOIN users u1 ON r.entry_by_user_id = u1.user_id
               LEFT JOIN users u2 ON r.exit_by_user_id = u2.user_id
               LEFT JOIN parking_slots s ON r.slot_id = s.slot_id
               LEFT JOIN floors f ON s.floor_id = f.floor_id
               WHERE r.slot_id = ? AND r.is_active = 1 AND r.exit_time IS NULL;""",
            (slot_id.strip(),)
        )
        row = cur.fetchone()
        if not row:
            return None
        return self._map_row_to_record(row)

    def create_entry(self, vehicle_number: str, vehicle_type: str, customer_name: str,
                     customer_phone: str, slot_id: str, entry_by_user_id: int,
                     hourly_rate_applied: float, entry_time: str = None) -> int:
        cur = self.conn.cursor()
        time_to_save = entry_time or now_iso()
        cur.execute(
            """INSERT INTO parking_records 
               (vehicle_number, vehicle_type, customer_name, customer_phone, slot_id,
                entry_time, entry_by_user_id, hourly_rate_applied, is_active, payment_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 'Pending');""",
            (vehicle_number.strip().upper(), vehicle_type, customer_name, customer_phone,
             slot_id, time_to_save, entry_by_user_id, hourly_rate_applied)
        )
        return cur.lastrowid

    def complete_exit(self, record_id: int, exit_time: str, exit_by_user_id: int,
                      duration_minutes: int, total_amount: float, receipt_number: str,
                      payment_status: str = "Paid"):
        cur = self.conn.cursor()
        cur.execute(
            """UPDATE parking_records
               SET exit_time = ?, exit_by_user_id = ?, total_duration_minutes = ?,
                   total_amount = ?, receipt_number = ?, payment_status = ?, is_active = 0
               WHERE record_id = ?;""",
            (exit_time, exit_by_user_id, duration_minutes, total_amount, receipt_number, payment_status, record_id)
        )

    def get_by_id(self, record_id: int) -> Optional[ParkingRecord]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT r.*, u1.username as entry_by_username, u2.username as exit_by_username,
                      f.floor_name as floor_name
               FROM parking_records r
               LEFT JOIN users u1 ON r.entry_by_user_id = u1.user_id
               LEFT JOIN users u2 ON r.exit_by_user_id = u2.user_id
               LEFT JOIN parking_slots s ON r.slot_id = s.slot_id
               LEFT JOIN floors f ON s.floor_id = f.floor_id
               WHERE r.record_id = ?;""",
            (record_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        return self._map_row_to_record(row)

    def list_records(self, status_filter: str = "all", vehicle_search: str = "",
                     slot_search: str = "", limit: int = 200) -> List[ParkingRecord]:
        cur = self.conn.cursor()
        query = """SELECT r.*, u1.username as entry_by_username, u2.username as exit_by_username,
                          f.floor_name as floor_name
                   FROM parking_records r
                   LEFT JOIN users u1 ON r.entry_by_user_id = u1.user_id
                   LEFT JOIN users u2 ON r.exit_by_user_id = u2.user_id
                   LEFT JOIN parking_slots s ON r.slot_id = s.slot_id
                   LEFT JOIN floors f ON s.floor_id = f.floor_id
                   WHERE 1=1"""
        params = []

        if status_filter == "active":
            query += " AND r.exit_time IS NULL"
        elif status_filter == "exited":
            query += " AND r.exit_time IS NOT NULL"

        if vehicle_search:
            query += " AND UPPER(r.vehicle_number) LIKE ?"
            params.append(f"%{vehicle_search.strip().upper()}%")

        if slot_search:
            query += " AND UPPER(r.slot_id) LIKE ?"
            params.append(f"%{slot_search.strip().upper()}%")

        query += " ORDER BY r.entry_time DESC LIMIT ?"
        params.append(limit)

        cur.execute(query, tuple(params))
        return [self._map_row_to_record(r) for r in cur.fetchall()]

    def count_today_stats(self) -> Dict[str, Any]:
        cur = self.conn.cursor()
        today_prefix = now_iso()[:10]  # YYYY-MM-DD
        
        # Today's entries
        cur.execute("SELECT COUNT(*) FROM parking_records WHERE entry_time LIKE ?;", (f"{today_prefix}%",))
        entries_today = cur.fetchone()[0]

        # Today's exits
        cur.execute("SELECT COUNT(*), COALESCE(SUM(total_amount), 0.0) FROM parking_records WHERE exit_time LIKE ?;", (f"{today_prefix}%",))
        exit_row = cur.fetchone()
        exits_today = exit_row[0]
        revenue_today = exit_row[1]

        return {
            "entries_today": entries_today,
            "exits_today": exits_today,
            "revenue_today": revenue_today
        }

    def _map_row_to_record(self, row: sqlite3.Row) -> ParkingRecord:
        return ParkingRecord(
            record_id=row["record_id"],
            vehicle_number=row["vehicle_number"],
            vehicle_type=row["vehicle_type"],
            customer_name=row["customer_name"],
            customer_phone=row["customer_phone"],
            slot_id=row["slot_id"],
            entry_time=row["entry_time"],
            exit_time=row["exit_time"],
            entry_by_user_id=row["entry_by_user_id"],
            exit_by_user_id=row["exit_by_user_id"],
            hourly_rate_applied=row["hourly_rate_applied"],
            total_duration_minutes=row["total_duration_minutes"],
            total_amount=row["total_amount"],
            payment_status=row["payment_status"],
            receipt_number=row["receipt_number"],
            notes=row["notes"],
            is_active=bool(row["is_active"]),
            entry_by_username=row["entry_by_username"],
            exit_by_username=row["exit_by_username"],
            floor_name=row["floor_name"] if "floor_name" in row.keys() else None,
        )


# ==============================================================================
# BUG REPORT REPOSITORY (TQM Q09)
# ==============================================================================
class BugRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_next_bug_id(self) -> str:
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM bug_reports;")
        count = cur.fetchone()[0] + 1
        return f"BUG-{count:03d}"

    def create(self, bug: BugReport) -> str:
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO bug_reports
               (bug_id, title, description, steps_to_reproduce, expected_result,
                actual_result, severity, priority, reported_by_user_id, assigned_to_user_id,
                status, resolution_notes, reported_at, resolved_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);""",
            (bug.bug_id, bug.title, bug.description, bug.steps_to_reproduce,
             bug.expected_result, bug.actual_result, bug.severity, bug.priority,
             bug.reported_by_user_id, bug.assigned_to_user_id, bug.status,
             bug.resolution_notes, bug.reported_at or now_iso(), bug.resolved_at)
        )
        return bug.bug_id

    def update_status(self, bug_id: str, new_status: str, resolution_notes: str = None, assigned_to_user_id: int = None):
        cur = self.conn.cursor()
        resolved_at = now_iso() if new_status in ("Resolved", "Closed") else None
        cur.execute(
            """UPDATE bug_reports
               SET status = ?, resolution_notes = COALESCE(?, resolution_notes),
                   assigned_to_user_id = COALESCE(?, assigned_to_user_id),
                   resolved_at = COALESCE(?, resolved_at)
               WHERE bug_id = ?;""",
            (new_status, resolution_notes, assigned_to_user_id, resolved_at, bug_id)
        )

    def list_all(self, status_filter: str = None, severity_filter: str = None) -> List[BugReport]:
        cur = self.conn.cursor()
        query = """SELECT b.*, u1.username as reporter_username, u2.username as assignee_username
                   FROM bug_reports b
                   LEFT JOIN users u1 ON b.reported_by_user_id = u1.user_id
                   LEFT JOIN users u2 ON b.assigned_to_user_id = u2.user_id
                   WHERE 1=1"""
        params = []
        if status_filter and status_filter != "All":
            query += " AND b.status = ?"
            params.append(status_filter)
        if severity_filter and severity_filter != "All":
            query += " AND b.severity = ?"
            params.append(severity_filter)
        query += " ORDER BY b.reported_at DESC;"

        cur.execute(query, tuple(params))
        bugs = []
        for row in cur.fetchall():
            bugs.append(BugReport(
                bug_id=row["bug_id"],
                title=row["title"],
                description=row["description"],
                steps_to_reproduce=row["steps_to_reproduce"],
                expected_result=row["expected_result"],
                actual_result=row["actual_result"],
                severity=row["severity"],
                priority=row["priority"],
                reported_by_user_id=row["reported_by_user_id"],
                assigned_to_user_id=row["assigned_to_user_id"],
                status=row["status"],
                resolution_notes=row["resolution_notes"],
                reported_at=row["reported_at"],
                resolved_at=row["resolved_at"],
                reporter_username=row["reporter_username"],
                assignee_username=row["assignee_username"]
            ))
        return bugs

    def get_statistics(self) -> Dict[str, Any]:
        cur = self.conn.cursor()
        cur.execute("SELECT status, COUNT(*) FROM bug_reports GROUP BY status;")
        status_counts = {r[0]: r[1] for r in cur.fetchall()}

        cur.execute("SELECT severity, COUNT(*) FROM bug_reports GROUP BY severity;")
        severity_counts = {r[0]: r[1] for r in cur.fetchall()}

        cur.execute("SELECT COUNT(*) FROM bug_reports;")
        total = cur.fetchone()[0]

        return {
            "total": total,
            "by_status": status_counts,
            "by_severity": severity_counts,
            "open": status_counts.get("Open", 0) + status_counts.get("In Progress", 0) + status_counts.get("Reopened", 0),
            "resolved": status_counts.get("Resolved", 0) + status_counts.get("Closed", 0)
        }


# ==============================================================================
# AUDIT LOG REPOSITORY
# ==============================================================================
class AuditRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def log(self, action: str, module: str, details: str, user_id: int = None, username: str = "System"):
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO audit_logs (timestamp, user_id, username, action, module, details)
               VALUES (?, ?, ?, ?, ?, ?);""",
            (now_iso(), user_id, username, action, module, details)
        )

    def list_recent(self, limit: int = 100) -> List[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT log_id, timestamp, user_id, username, action, module, details
               FROM audit_logs ORDER BY timestamp DESC LIMIT ?;""",
            (limit,)
        )
        return [dict(r) for r in cur.fetchall()]


# ==============================================================================
# SETTINGS REPOSITORY
# ==============================================================================
class SettingsRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get(self, key: str, default: str = "") -> str:
        cur = self.conn.cursor()
        cur.execute("SELECT setting_value FROM system_settings WHERE setting_key = ?;", (key,))
        row = cur.fetchone()
        return row[0] if row else default

    def set(self, key: str, value: str, description: str = None):
        cur = self.conn.cursor()
        cur.execute(
            """INSERT INTO system_settings (setting_key, setting_value, description, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(setting_key) DO UPDATE SET
                   setting_value = excluded.setting_value,
                   updated_at = excluded.updated_at;""",
            (key, str(value), description, now_iso())
        )

