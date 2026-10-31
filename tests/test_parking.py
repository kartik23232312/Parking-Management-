"""
ParkSmart — Parking Operations Service Unit Tests
=================================================
Verifies vehicle entry, exit, duplicate checks, slot state transitions,
billing snapshots, receipt generation, and CSV export.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
import os
import tempfile
from database.connection import get_connection
from database.schema import initialize_database
from services.parking_service import ParkingService
from database.repositories import SlotRepository, UserRepository
from utils.exceptions import DuplicateVehicleError, SlotUnavailableError, ValidationError


class TestParkingService(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.parking = ParkingService(conn=self.conn)
        self.slot_repo = SlotRepository(self.conn)

        # Seed an attendant user for foreign key integrity
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("AttendantPass123", salt)
        self.attendant_id = user_repo.create("attendant1", pwd_hash, salt, "Sam Attendant", 2)
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_successful_vehicle_entry(self):
        record = self.parking.register_entry(
            vehicle_number="MH12AB1234",
            vehicle_type="Car",
            slot_id="P001",
            user_id=self.attendant_id,
            username="attendant1",
            customer_name="Alice",
            customer_phone="9876543210"
        )
        self.assertIsNotNone(record)
        self.assertEqual(record.vehicle_number, "MH12AB1234")
        self.assertEqual(record.slot_id, "P001")
        self.assertEqual(record.hourly_rate_applied, 30.00)
        self.assertTrue(record.is_currently_parked)

        # Slot status must now be Occupied
        slot = self.slot_repo.get_by_id("P001")
        self.assertEqual(slot.status, "Occupied")

    def test_duplicate_vehicle_prevention(self):
        self.parking.register_entry(
            vehicle_number="DL01AB9999",
            vehicle_type="Car",
            slot_id="P002",
            user_id=self.attendant_id,
            username="attendant1"
        )
        # Attempting to park the same vehicle in another slot
        with self.assertRaises(DuplicateVehicleError):
            self.parking.register_entry(
                vehicle_number="DL01AB9999",
                vehicle_type="Car",
                slot_id="P003",
                user_id=self.attendant_id,
                username="attendant1"
            )

    def test_occupied_slot_prevention(self):
        self.parking.register_entry(
            vehicle_number="DL01AB1111",
            vehicle_type="Car",
            slot_id="P004",
            user_id=self.attendant_id,
            username="attendant1"
        )
        # Attempting to assign already occupied P004 to another car
        with self.assertRaises(SlotUnavailableError):
            self.parking.register_entry(
                vehicle_number="KA05CD2222",
                vehicle_type="Car",
                slot_id="P004",
                user_id=self.attendant_id,
                username="attendant1"
            )

    def test_successful_vehicle_exit_and_slot_release(self):
        rec = self.parking.register_entry(
            vehicle_number="UP16EF5555",
            vehicle_type="Car",
            slot_id="P005",
            user_id=self.attendant_id,
            username="attendant1"
        )
        # Process checkout
        result = self.parking.process_exit(
            record_id=rec.record_id,
            user_id=self.attendant_id,
            username="attendant1"
        )
        self.assertTrue(result["success"])
        self.assertIn("REC-", result["receipt_number"])
        self.assertIn("PARKSMART PARKING SYSTEM", result["receipt_text"])

        # Slot P005 must be back to Available
        slot = self.slot_repo.get_by_id("P005")
        self.assertEqual(slot.status, "Available")

    def test_search_active_vehicle(self):
        self.parking.register_entry(
            vehicle_number="HR26XY7777",
            vehicle_type="Car",
            slot_id="P006",
            user_id=self.attendant_id,
            username="attendant1"
        )
        # Search by registration
        by_reg = self.parking.search_active_vehicle("hr26xy7777")
        self.assertIsNotNone(by_reg)
        self.assertEqual(by_reg.vehicle_number, "HR26XY7777")

        # Search by slot
        by_slot = self.parking.search_active_vehicle("p006")
        self.assertIsNotNone(by_slot)
        self.assertEqual(by_slot.vehicle_number, "HR26XY7777")

    def test_dashboard_metrics(self):
        metrics = self.parking.get_dashboard_metrics()
        self.assertEqual(metrics["total_slots"], 20)
        self.assertEqual(metrics["available_slots"], 20)
        self.assertEqual(metrics["occupied_slots"], 0)

        # Park a vehicle
        self.parking.register_entry("TN01AA0001", "Car", "P007", self.attendant_id, "attendant1")
        metrics_after = self.parking.get_dashboard_metrics()
        self.assertEqual(metrics_after["available_slots"], 19)
        self.assertEqual(metrics_after["occupied_slots"], 1)
        self.assertEqual(metrics_after["occupancy_percentage"], 5.0)

    def test_csv_export(self):
        self.parking.register_entry("TN01AA0002", "Bike", "P008", self.attendant_id, "attendant1")
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            exported_path = self.parking.export_records_to_csv(filepath=tmp_path)
            self.assertTrue(os.path.exists(exported_path))
            with open(exported_path, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertIn("Vehicle Number", content)
                self.assertIn("TN01AA0002", content)
                self.assertIn("P008", content)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()

