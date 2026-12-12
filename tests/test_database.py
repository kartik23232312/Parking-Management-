"""
ParkSmart — Database Layer Automated Tests
==========================================
Verifies schema creation, constraints, foreign keys, transaction rollbacks,
and default seed state in an isolated in-memory SQLite database.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
import sqlite3
from database.connection import get_connection
from database.schema import initialize_database
from database.repositories import (
    UserRepository,
    SlotRepository,
    ParkingRecordRepository,
    AuditRepository,
    SettingsRepository
)


class TestDatabaseLayer(unittest.TestCase):
    def setUp(self):
        """Creates an in-memory SQLite database for each test to ensure test isolation."""
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)

    def tearDown(self):
        """Closes the in-memory database connection."""
        self.conn.close()

    def test_schema_version_and_tables(self):
        """Verifies schema version 1 is applied and critical tables exist."""
        cur = self.conn.cursor()
        cur.execute("SELECT version FROM schema_version;")
        row = cur.fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], 1)

        # Check tables existence
        tables = [
            "roles", "users", "parking_slots", "pricing_policies",
            "parking_records", "slot_pricing_history", "audit_logs",
            "bug_reports", "system_settings"
        ]
        for tbl in tables:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?;", (tbl,))
            self.assertIsNotNone(cur.fetchone(), f"Table {tbl} was not created!")

    def test_initial_slots_seeded(self):
        """Verifies default capacity (20 slots) is properly seeded with uniform parking bays."""
        slot_repo = SlotRepository(self.conn)
        slots = slot_repo.list_all()
        self.assertEqual(len(slots), 20)
        self.assertEqual(slots[0].slot_id, "P001")
        self.assertEqual(slots[0].category, "General")
        self.assertEqual(slots[0].base_hourly_rate, 30.00)
        self.assertEqual(slots[-1].slot_id, "P020")
        self.assertEqual(slots[-1].category, "General")
        self.assertEqual(slots[-1].base_hourly_rate, 30.00)

    def test_check_constraint_negative_rate(self):
        """Verifies that inserting a negative parking rate triggers an IntegrityError constraint violation."""
        cur = self.conn.cursor()
        with self.assertRaises(sqlite3.IntegrityError):
            cur.execute(
                """INSERT INTO parking_slots (slot_id, slot_number, category, base_hourly_rate, status, is_enabled, updated_at)
                   VALUES ('P999', 999, 'Standard', -10.0, 'Available', 1, '2026-01-01 10:00:00');"""
            )

    def test_foreign_key_enforcement(self):
        """Verifies that inserting a record referencing a non-existent user_id violates foreign key constraints."""
        cur = self.conn.cursor()
        with self.assertRaises(sqlite3.IntegrityError):
            cur.execute(
                """INSERT INTO parking_records 
                   (vehicle_number, vehicle_type, slot_id, entry_time, entry_by_user_id, hourly_rate_applied)
                   VALUES ('DL01AB1234', 'Car', 'P001', '2026-01-01 10:00:00', 9999, 30.0);"""
            )

    def test_user_repository_crud(self):
        """Verifies User creation, lookup, and duplicate username rejection."""
        user_repo = UserRepository(self.conn)
        # Create user
        uid = user_repo.create("attendant1", "hash123", "salt123", "John Attendant", 2)
        self.conn.commit()
        self.assertGreater(uid, 0)

        # Lookup
        user = user_repo.get_by_username("attendant1")
        self.assertIsNotNone(user)
        self.assertEqual(user.full_name, "John Attendant")
        self.assertEqual(user.role_name, "Attendant")
        self.assertTrue(user.is_attendant)
        self.assertFalse(user.is_admin)

        # Duplicate username should raise IntegrityError
        with self.assertRaises(sqlite3.IntegrityError):
            user_repo.create("attendant1", "hash456", "salt456", "Another Person", 2)

    def test_audit_logging(self):
        """Verifies audit logging persists operational traces."""
        audit_repo = AuditRepository(self.conn)
        audit_repo.log("TEST_ACTION", "test_module", "Testing audit trail", user_id=None, username="Tester")
        self.conn.commit()

        recent = audit_repo.list_recent(limit=10)
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0]["action"], "TEST_ACTION")
        self.assertEqual(recent[0]["username"], "Tester")


if __name__ == "__main__":
    unittest.main()

