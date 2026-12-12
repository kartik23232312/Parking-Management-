"""
ParkSmart — Reporting & Analytics Service Unit Tests
===================================================
Verifies financial aggregations, 7-day trend calculations, vehicle type distributions,
slot utilization rankings, and CSV export.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
import os
import tempfile
from datetime import datetime
from database.connection import get_connection
from database.schema import initialize_database
from services.report_service import ReportService
from database.repositories import ParkingRecordRepository, UserRepository


class TestReportService(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.report_service = ReportService(conn=self.conn)

        # Seed attendant and sample records
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("AttendantPass123", salt)
        uid = user_repo.create("attendant1", pwd_hash, salt, "Attendant Sam", 2)

        record_repo = ParkingRecordRepository(self.conn)
        today = datetime.now().strftime("%Y-%m-%d")
        # Entry 1 (completed exit with fee 60.0)
        rec1 = record_repo.create_entry("DL01AA1111", "Car", None, None, "P001", uid, 30.0, f"{today} 09:00:00")
        record_repo.complete_exit(rec1, f"{today} 11:00:00", uid, 120, 60.0, "REC-001")

        # Entry 2 (completed exit with fee 25.0)
        rec2 = record_repo.create_entry("MH12BB2222", "Bike", None, None, "P001", uid, 30.0, f"{today} 10:00:00")
        record_repo.complete_exit(rec2, f"{today} 11:00:00", uid, 60, 25.0, "REC-002")

        # Entry 3 (active parked)
        record_repo.create_entry("KA05CC3333", "Car", None, None, "P002", uid, 30.0, f"{today} 11:30:00")
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_financial_summary(self):
        fin = self.report_service.get_financial_summary()
        self.assertEqual(fin["total_revenue"], 85.00)
        self.assertEqual(fin["today_revenue"], 85.00)
        self.assertEqual(fin["total_vehicles"], 3)

    def test_daily_revenue_trend(self):
        trend = self.report_service.get_daily_revenue_trend(days=7)
        self.assertEqual(len(trend["labels"]), 7)
        self.assertEqual(len(trend["values"]), 7)
        self.assertEqual(trend["values"][-1], 85.00)

    def test_vehicle_type_distribution(self):
        vdist = self.report_service.get_vehicle_type_distribution()
        self.assertIn("Car", vdist)
        self.assertIn("Bike", vdist)
        self.assertEqual(vdist["Car"][0], 2)
        self.assertEqual(vdist["Bike"][0], 1)

    def test_most_used_slots(self):
        top_slots = self.report_service.get_most_used_slots(limit=5)
        self.assertGreaterEqual(len(top_slots), 1)
        self.assertEqual(top_slots[0]["slot_id"], "P001")
        self.assertEqual(top_slots[0]["total_uses"], 2)
        self.assertEqual(top_slots[0]["revenue_generated"], 85.00)

    def test_export_summary_csv(self):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            exported = self.report_service.export_summary_csv(filepath=tmp_path)
            self.assertTrue(os.path.exists(exported))
            with open(exported, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertIn("PARKSMART EXECUTIVE FINANCIAL", content)
                self.assertIn("85.00", content)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
