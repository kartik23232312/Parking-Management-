"""
ParkSmart — Dynamic Parking Capacity Unit Tests
==============================================
Verifies dynamic slot expansion, safe contraction, protection of occupied slots,
preservation of historical records, and boundary checks.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
from database.connection import get_connection
from database.schema import initialize_database
from services.capacity_service import CapacityService
from database.repositories import SlotRepository, ParkingRecordRepository, UserRepository
from utils.exceptions import CapacityError, ValidationError


class TestCapacityService(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.cap_service = CapacityService(conn=self.conn)
        self.slot_repo = SlotRepository(self.conn)

        # Create an admin user for foreign key integrity in tests
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("AdminPass123", salt)
        self.admin_id = user_repo.create("admin", pwd_hash, salt, "Administrator", 1)
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_initial_capacity(self):
        self.assertEqual(self.cap_service.get_current_capacity(), 20)

    def test_expand_capacity(self):
        res = self.cap_service.update_capacity(25, admin_user_id=self.admin_id, username="admin")
        self.assertTrue(res["success"])
        self.assertEqual(res["new_capacity"], 25)
        self.assertEqual(res["slots_added"], 5)
        self.assertEqual(self.cap_service.get_current_capacity(), 25)

        # Verify new slot P025 exists
        slot_25 = self.slot_repo.get_by_id("P025")
        self.assertIsNotNone(slot_25)
        self.assertEqual(slot_25.status, "Available")

    def test_reduce_capacity_safely(self):
        # Expand to 25 then reduce back to 20
        self.cap_service.update_capacity(25, admin_user_id=self.admin_id, username="admin")
        res = self.cap_service.update_capacity(20, admin_user_id=self.admin_id, username="admin")
        self.assertTrue(res["success"])
        self.assertEqual(res["new_capacity"], 20)
        self.assertEqual(self.cap_service.get_current_capacity(), 20)

        # Slot P025 should be safely deleted (no history)
        self.assertIsNone(self.slot_repo.get_by_id("P025"))

    def test_reject_reduction_if_slot_is_occupied(self):
        # Mark P020 as occupied
        self.slot_repo.update_status("P020", "Occupied")
        self.conn.commit()

        # Attempt to reduce capacity from 20 to 18 (which would affect P020 and P019)
        with self.assertRaises(CapacityError) as ctx:
            self.cap_service.update_capacity(18, admin_user_id=self.admin_id, username="admin")

        self.assertIn("P020", str(ctx.exception))
        self.assertIn("Occupied", str(ctx.exception))

    def test_preserves_historical_records_on_reduction(self):
        # Create user and completed parking record for P020
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("Pass1234", salt)
        uid = user_repo.create("attendant1", pwd_hash, salt, "Attendant 1", 2)

        record_repo = ParkingRecordRepository(self.conn)
        rec_id = record_repo.create_entry("DL01AB9999", "Car", "John", "9876543210", "P020", uid, 30.0)
        record_repo.complete_exit(rec_id, "2026-01-01 12:00:00", uid, 60, 30.0, "REC-001")
        # Slot P020 is now available, but has a historical reference
        self.slot_repo.update_status("P020", "Available")
        self.conn.commit()

        # Reduce capacity from 20 to 19 (affects P020)
        res = self.cap_service.update_capacity(19, admin_user_id=self.admin_id, username="admin")
        self.assertTrue(res["success"])
        self.assertEqual(self.cap_service.get_current_capacity(), 19)

        # Critical Check: P020 is NOT hard-deleted; it is disabled so historical records remain intact!
        slot_20 = self.slot_repo.get_by_id("P020")
        self.assertIsNotNone(slot_20)
        self.assertFalse(slot_20.is_enabled)
        self.assertEqual(slot_20.status, "Maintenance")

        # Record still points to P020 without foreign key violation!
        rec = record_repo.get_by_id(rec_id)
        self.assertIsNotNone(rec)
        self.assertEqual(rec.slot_id, "P020")

    def test_capacity_boundary_validation(self):
        with self.assertRaises(ValidationError):
            self.cap_service.update_capacity(0, admin_user_id=1, username="admin")
        with self.assertRaises(ValidationError):
            self.cap_service.update_capacity(1000, admin_user_id=1, username="admin")


if __name__ == "__main__":
    unittest.main()
