"""
ParkSmart — TQM Q09 Bug Tracker Unit Tests
=========================================
Verifies defect creation, status progression, validation guards,
TQM metrics aggregation, and CSV export.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
import os
import tempfile
from database.connection import get_connection
from database.schema import initialize_database
from services.bug_service import BugService
from database.repositories import UserRepository
from utils.exceptions import ValidationError


class TestBugService(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.bug_service = BugService(conn=self.conn)

        # Seed reporter user for foreign key integrity
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("TesterPass123", salt)
        self.tester_id = user_repo.create("tester1", pwd_hash, salt, "QA Tester", 2)
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_create_bug_success(self):
        bug = self.bug_service.create_bug(
            title="Receipt text misalignment on mobile display",
            description="When printing receipts, monospace column 4 shifted right.",
            severity="Medium",
            priority="High",
            reported_by_user_id=self.tester_id,
            reporter_username="tester1",
            steps_to_reproduce="1. Checkout vehicle\n2. View receipt",
            expected_result="Columns align",
            actual_result="Column shifted"
        )
        self.assertIsNotNone(bug)
        self.assertEqual(bug.bug_id, "BUG-001")
        self.assertEqual(bug.status, "Open")
        self.assertEqual(bug.severity, "Medium")

        # Second bug should increment ID
        bug2 = self.bug_service.create_bug(
            title="Second issue",
            description="Details",
            severity="Low",
            priority="Low",
            reported_by_user_id=self.tester_id,
            reporter_username="tester1"
        )
        self.assertEqual(bug2.bug_id, "BUG-002")

    def test_update_status_and_resolution(self):
        bug = self.bug_service.create_bug(
            title="Grace period calculation bug",
            description="Billed for 10 min parking",
            severity="Critical",
            priority="Urgent",
            reported_by_user_id=self.tester_id,
            reporter_username="tester1"
        )
        # Update to Resolved
        self.bug_service.update_status(
            bug_id=bug.bug_id,
            new_status="Resolved",
            user_id=self.tester_id,
            username="tester1",
            resolution_notes="Fixed grace period check in pricing_service.py"
        )

        bugs = self.bug_service.list_bugs(status_filter="Resolved")
        self.assertEqual(len(bugs), 1)
        self.assertEqual(bugs[0].bug_id, bug.bug_id)
        self.assertEqual(bugs[0].resolution_notes, "Fixed grace period check in pricing_service.py")
        self.assertIsNotNone(bugs[0].resolved_at)

    def test_bug_statistics_aggregation(self):
        self.bug_service.create_bug("Bug 1", "Desc 1", "Critical", "Urgent", self.tester_id, "tester1")
        self.bug_service.create_bug("Bug 2", "Desc 2", "High", "High", self.tester_id, "tester1")
        b3 = self.bug_service.create_bug("Bug 3", "Desc 3", "Low", "Low", self.tester_id, "tester1")
        self.bug_service.update_status(b3.bug_id, "Closed", self.tester_id, "tester1", "Won't fix")

        stats = self.bug_service.get_statistics()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["open"], 2)
        self.assertEqual(stats["resolved"], 1)
        self.assertEqual(stats["by_severity"]["Critical"], 1)

    def test_validation_errors(self):
        # Empty title
        with self.assertRaises(ValidationError):
            self.bug_service.create_bug("", "Desc", "Low", "Low", self.tester_id, "tester1")

        # Invalid severity
        with self.assertRaises(ValidationError):
            self.bug_service.create_bug("Title", "Desc", "SuperCatastrophic", "Low", self.tester_id, "tester1")

    def test_export_bugs_csv(self):
        self.bug_service.create_bug("Export Bug", "Desc", "Medium", "High", self.tester_id, "tester1")
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            exported = self.bug_service.export_bugs_to_csv(filepath=tmp_path)
            self.assertTrue(os.path.exists(exported))
            with open(exported, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertIn("Bug ID", content)
                self.assertIn("Export Bug", content)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()

