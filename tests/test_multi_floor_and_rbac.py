"""
ParkSmart — Multi-Floor Building & Role Separation Tests
========================================================
Verifies multi-floor schema, v1->v2 migration safety, adding extra floors &
slots per floor, Admin billing function updates, and strict enforcement that
Administrators cannot perform vehicle entry or exit operations.
"""

import io
import json
import os
import sqlite3
import tempfile
import unittest

from database.connection import get_connection
from database.migrations import apply_migrations
from database.repositories import FloorRepository, SlotRepository, UserRepository
from database.schema import initialize_database
from services.auth_service import AuthService
from services.capacity_service import CapacityService
from services.parking_service import ParkingService
from services.pricing_service import PricingService
from utils.exceptions import CapacityError, PermissionDeniedError, SlotUnavailableError
from utils.security import generate_salt, hash_password
from web.app import create_app


class TestMultiFloorAndRBAC(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.auth = AuthService(self.conn)
        self.cap = CapacityService(self.conn)
        self.pricing = PricingService(self.conn)
        self.parking = ParkingService(self.conn)
        self.floor_repo = FloorRepository(self.conn)
        self.slot_repo = SlotRepository(self.conn)

        self.admin = self.auth.setup_initial_admin("sysadmin", "AdminPass1", "System Admin")
        salt = generate_salt()
        self.attendant_id = UserRepository(self.conn).create(
            "gate_op", hash_password("GatePass1", salt), salt, "Gate Operator", 2
        )
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_default_two_floors_and_slot_assignment(self):
        floors = self.floor_repo.list_with_stats()
        self.assertEqual(len(floors), 2)
        self.assertEqual(floors[0]["floor_code"], "G")
        self.assertEqual(floors[0]["total_slots"], 10)
        self.assertEqual(floors[1]["floor_code"], "L1")
        self.assertEqual(floors[1]["total_slots"], 10)

    def test_add_extra_floor_and_slots_to_floor(self):
        res = self.cap.add_floor(
            floor_code="L2",
            floor_name="Second Floor (L2)",
            floor_number=2,
            initial_slots=4,
            category="Premium",
            admin_user_id=self.admin.user_id,
            username=self.admin.username,
        )
        self.assertTrue(res["success"])
        self.assertEqual(len(res["added_slot_ids"]), 4)
        self.assertEqual(res["added_slot_ids"], ["P021", "P022", "P023", "P024"])
        self.assertEqual(self.cap.get_current_capacity(), 24)

        new_floor_id = res["floor"].floor_id
        add_res = self.cap.add_slots_to_floor(
            floor_id=new_floor_id,
            count=3,
            category="VIP",
            admin_user_id=self.admin.user_id,
            username=self.admin.username,
        )
        self.assertEqual(add_res["added_slot_ids"], ["P025", "P026", "P027"])
        slot_27 = self.slot_repo.get_by_id("P027")
        self.assertEqual(slot_27.floor_id, new_floor_id)
        self.assertEqual(slot_27.category, "General")
        self.assertEqual(slot_27.floor_name, "Second Floor (L2)")

    def test_admin_cannot_perform_entry_or_exit_in_service(self):
        with self.assertRaises(PermissionDeniedError):
            self.parking.register_entry(
                vehicle_number="MH12AA1111",
                vehicle_type="Car",
                slot_id="P001",
                user_id=self.admin.user_id,
                username=self.admin.username,
            )

        rec = self.parking.register_entry(
            vehicle_number="MH12AA1111",
            vehicle_type="Car",
            slot_id="P001",
            user_id=self.attendant_id,
            username="gate_op",
        )
        with self.assertRaises(PermissionDeniedError):
            self.parking.process_exit(
                record_id=rec.record_id,
                user_id=self.admin.user_id,
                username=self.admin.username,
            )

    def test_floor_deactivation_blocked_when_occupied(self):
        self.parking.register_entry(
            vehicle_number="DL01XY4444",
            vehicle_type="Car",
            slot_id="P001",
            user_id=self.attendant_id,
            username="gate_op",
        )
        with self.assertRaises(CapacityError):
            self.cap.update_floor(
                floor_id=1,
                floor_name="Ground Floor (G)",
                description="Maintenance",
                is_active=False,
                admin_user_id=self.admin.user_id,
                username=self.admin.username,
            )

    def test_admin_update_slot_status_and_billing_rules(self):
        self.cap.update_slot_status("P003", "Maintenance", self.admin.user_id, self.admin.username)
        with self.assertRaises(SlotUnavailableError):
            self.parking.register_entry("KA01AB1234", "Car", "P003", self.attendant_id, "gate_op")

        updated = self.pricing.update_billing_rules(
            grace_period_minutes=5,
            minimum_charge=40.0,
            multipliers={"Car": 1.25},
            admin_user_id=self.admin.user_id,
            username=self.admin.username,
        )
        self.assertEqual(updated["grace_period_minutes"], 5)
        self.assertEqual(updated["minimum_charge"], 40.0)
        bill = self.pricing.calculate_bill(30.0, "Car", 10)
        self.assertFalse(bill["is_grace_period"])
        self.assertEqual(bill["total_amount"], 40.0)

    def test_vehicle_type_only_pricing_ignores_slot_differences(self):
        # Update Car = ₹40/hr and Bike = ₹15/hr
        self.pricing.update_billing_rules(
            grace_period_minutes=15,
            minimum_charge=20.0,
            vehicle_rates={"Car": 40.0, "Bike": 15.0},
            admin_user_id=self.admin.user_id,
            username=self.admin.username,
        )
        rec_car = self.parking.register_entry("MH12CC1111", "Car", "P001", self.attendant_id, "gate_op")
        rec_bike = self.parking.register_entry("MH12BK2222", "Bike", "P020", self.attendant_id, "gate_op")
        self.assertEqual(rec_car.hourly_rate_applied, 40.0)
        self.assertEqual(rec_bike.hourly_rate_applied, 15.0)

    def test_v1_to_v2_migration_preserves_existing_slots(self):
        legacy = get_connection(":memory:")
        legacy.executescript(
            """
            CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            CREATE TABLE parking_slots (
                slot_id TEXT PRIMARY KEY,
                slot_number INTEGER UNIQUE NOT NULL,
                category TEXT NOT NULL DEFAULT 'Standard',
                base_hourly_rate REAL NOT NULL DEFAULT 30.0,
                status TEXT NOT NULL DEFAULT 'Available',
                is_enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            );
            INSERT INTO schema_version VALUES (1, '2026-10-31 10:00:00');
            INSERT INTO parking_slots VALUES ('P001', 1, 'Standard', 30.0, 'Available', 1, '2026-10-31 10:00:00');
            INSERT INTO parking_slots VALUES ('P015', 15, 'Premium', 50.0, 'Occupied', 1, '2026-10-31 10:00:00');
            """
        )
        apply_migrations(legacy)
        cur = legacy.cursor()
        cur.execute("SELECT floor_id FROM parking_slots WHERE slot_id = 'P001';")
        self.assertEqual(cur.fetchone()[0], 1)
        cur.execute("SELECT floor_id FROM parking_slots WHERE slot_id = 'P015';")
        self.assertEqual(cur.fetchone()[0], 2)
        legacy.close()

    def test_v1_with_records_migrates_and_registers_entry_without_broken_fk(self):
        legacy = get_connection(":memory:")
        legacy.executescript(
            """
            CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            CREATE TABLE roles (role_id INTEGER PRIMARY KEY, role_name TEXT UNIQUE NOT NULL, description TEXT);
            CREATE TABLE users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, salt TEXT NOT NULL,
                full_name TEXT NOT NULL, role_id INTEGER NOT NULL REFERENCES roles(role_id),
                is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE parking_slots (
                slot_id TEXT PRIMARY KEY, slot_number INTEGER UNIQUE NOT NULL,
                category TEXT NOT NULL DEFAULT 'Standard' CHECK(category IN ('Standard', 'Premium', 'VIP', 'Disabled/EV')),
                base_hourly_rate REAL NOT NULL DEFAULT 30.0,
                status TEXT NOT NULL DEFAULT 'Available', is_enabled INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL
            );
            CREATE TABLE pricing_policies (
                policy_id INTEGER PRIMARY KEY AUTOINCREMENT, policy_name TEXT NOT NULL,
                vehicle_type TEXT UNIQUE NOT NULL, multiplier REAL NOT NULL DEFAULT 1.0, is_active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE parking_records (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_number TEXT NOT NULL, vehicle_type TEXT NOT NULL,
                customer_name TEXT, customer_phone TEXT,
                slot_id TEXT NOT NULL REFERENCES parking_slots(slot_id) ON DELETE RESTRICT,
                entry_time TEXT NOT NULL, exit_time TEXT,
                entry_by_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
                exit_by_user_id INTEGER REFERENCES users(user_id) ON DELETE RESTRICT,
                hourly_rate_applied REAL NOT NULL, total_duration_minutes INTEGER, total_amount REAL,
                payment_status TEXT NOT NULL DEFAULT 'Pending', receipt_number TEXT UNIQUE, notes TEXT,
                is_active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE slot_pricing_history (
                history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                slot_id TEXT NOT NULL REFERENCES parking_slots(slot_id) ON DELETE RESTRICT,
                old_rate REAL NOT NULL, new_rate REAL NOT NULL,
                changed_by_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
                changed_at TEXT NOT NULL, reason TEXT
            );
            CREATE TABLE audit_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
                user_id INTEGER, username TEXT NOT NULL, action TEXT NOT NULL,
                module TEXT NOT NULL, details TEXT NOT NULL, ip_or_host TEXT
            );
            CREATE TABLE system_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL, description TEXT, updated_at TEXT NOT NULL);
            INSERT INTO schema_version VALUES (1, '2026-10-31 10:00:00');
            INSERT INTO roles VALUES (1, 'Admin', 'Admin'), (2, 'Attendant', 'Attendant');
            INSERT INTO users VALUES (1, 'att1', 'h', 's', 'Att One', 2, 1, '2026-10-31 10:00:00', '2026-10-31 10:00:00');
            INSERT INTO parking_slots VALUES ('P001', 1, 'Premium', 50.0, 'Available', 1, '2026-10-31 10:00:00');
            INSERT INTO pricing_policies VALUES (1, 'Car', 'Car', 1.0, 1);
            """
        )
        apply_migrations(legacy)
        cur = legacy.cursor()
        cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE sql LIKE '%legacy%';")
        self.assertEqual(cur.fetchone()[0], 0)

        rec = ParkingService(legacy).register_entry("MH12ZZ1234", "Car", "P001", 1, "att1")
        self.assertEqual(rec.vehicle_number, "MH12ZZ1234")
        legacy.close()

    def test_web_api_admin_blocked_from_entry_exit_and_can_manage_floors(self):
        fd, db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            app = create_app(db_path=db_path)

            def call(method, path, body=None, cookie=None, query=""):
                raw = json.dumps(body).encode("utf-8") if body is not None else b""
                env = {
                    "REQUEST_METHOD": method,
                    "PATH_INFO": path,
                    "QUERY_STRING": query,
                    "CONTENT_LENGTH": str(len(raw)),
                    "wsgi.input": io.BytesIO(raw),
                    "wsgi.url_scheme": "http",
                }
                if cookie:
                    env["HTTP_COOKIE"] = cookie
                cap = {}

                def sr(status, headers):
                    cap["status"] = int(status.split(" ", 1)[0])
                    cap["headers"] = headers

                out = b"".join(app(env, sr))
                return cap["status"], cap["headers"], json.loads(out.decode("utf-8"))

            st, hdrs, _ = call(
                "POST",
                "/api/setup",
                {"full_name": "Boss", "username": "bossadmin", "password": "Password1", "confirm_password": "Password1"},
            )
            self.assertEqual(st, 201)
            admin_cookie = [v.split(";", 1)[0] for k, v in hdrs if k.lower() == "set-cookie"][0]

            # Admin cannot register vehicle entry or search active exit
            st_ent, _, _ = call(
                "POST",
                "/api/parking/entry",
                {"vehicle_number": "MH12AA1000", "vehicle_type": "Car", "slot_id": "P001"},
                cookie=admin_cookie,
            )
            self.assertEqual(st_ent, 403)

            st_act, _, _ = call("GET", "/api/parking/active", cookie=admin_cookie, query="q=P001")
            self.assertEqual(st_act, 403)

            st_exit, _, _ = call(
                "POST",
                "/api/parking/exit",
                {"record_id": 1, "payment_status": "Paid"},
                cookie=admin_cookie,
            )
            self.assertEqual(st_exit, 403)

            # Admin CAN add extra floor, add slots, and update billing functions
            st_fl, _, fl_res = call(
                "POST",
                "/api/floors",
                {"floor_code": "L3", "floor_name": "Third Floor (L3)", "floor_number": 3, "initial_slots": 3},
                cookie=admin_cookie,
            )
            self.assertEqual(st_fl, 201)
            self.assertEqual(len(fl_res["added_slot_ids"]), 3)

            st_rules, _, rules_res = call(
                "POST",
                "/api/billing-rules",
                {"grace_period_minutes": 10, "minimum_charge": 25.0, "multipliers": {"Car": 1.1}},
                cookie=admin_cookie,
            )
            self.assertEqual(st_rules, 200)
            self.assertEqual(rules_res["rules"]["grace_period_minutes"], 10)
        finally:
            for suffix in ("", "-wal", "-shm"):
                p = db_path + suffix
                if os.path.exists(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass


if __name__ == "__main__":
    unittest.main()
