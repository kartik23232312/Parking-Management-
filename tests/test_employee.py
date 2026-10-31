"""
ParkSmart — Employee Service Unit Tests
=======================================
Verifies employee creation, duplicate checks, password resets,
account status toggle, and lockout protection for sole admin.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
from database.connection import get_connection
from database.schema import initialize_database
from services.employee_service import EmployeeService
from services.auth_service import AuthService
from database.repositories import UserRepository
from utils.exceptions import ValidationError


class TestEmployeeService(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.auth = AuthService(conn=self.conn)
        self.employee_service = EmployeeService(conn=self.conn)

        # Setup initial admin
        self.admin = self.auth.setup_initial_admin("chief_admin", "AdminPass123", "Chief Administrator")
        self.auth.login("chief_admin", "AdminPass123")

    def tearDown(self):
        self.conn.close()

    def test_create_employee_success(self):
        emp = self.employee_service.create_employee(
            username="attendant_mark",
            password="MarkPass123",
            full_name="Mark Smith",
            role_name="Attendant",
            admin_user_id=self.admin.user_id,
            admin_username=self.admin.username
        )
        self.assertIsNotNone(emp)
        self.assertEqual(emp.username, "attendant_mark")
        self.assertEqual(emp.role_name, "Attendant")
        self.assertTrue(emp.is_active)

    def test_duplicate_username_rejected(self):
        self.employee_service.create_employee(
            username="attendant_mark",
            password="MarkPass123",
            full_name="Mark Smith",
            admin_user_id=self.admin.user_id,
            admin_username=self.admin.username
        )
        with self.assertRaises(ValidationError):
            self.employee_service.create_employee(
                username="attendant_mark",
                password="AnotherPass123",
                full_name="Mark Two",
                admin_user_id=self.admin.user_id,
                admin_username=self.admin.username
            )

    def test_reset_password(self):
        emp = self.employee_service.create_employee(
            username="attendant_lisa",
            password="LisaPass123",
            full_name="Lisa Ray",
            admin_user_id=self.admin.user_id,
            admin_username=self.admin.username
        )
        # Reset password
        self.employee_service.reset_password(
            user_id=emp.user_id,
            new_password="NewPass1234",
            admin_user_id=self.admin.user_id,
            admin_username=self.admin.username
        )
        # Verify login with new password
        logged_in = self.auth.login("attendant_lisa", "NewPass1234")
        self.assertEqual(logged_in.username, "attendant_lisa")

    def test_toggle_status_and_protect_only_admin(self):
        emp = self.employee_service.create_employee(
            username="temp_user",
            password="TempPass123",
            full_name="Temporary User",
            admin_user_id=self.admin.user_id,
            admin_username=self.admin.username
        )
        # Deactivate
        self.employee_service.toggle_status(emp.user_id, is_active=False, admin_user_id=self.admin.user_id, admin_username=self.admin.username)
        user_repo = UserRepository(self.conn)
        self.assertFalse(user_repo.get_by_id(emp.user_id).is_active)

        # Reactivate
        self.employee_service.toggle_status(emp.user_id, is_active=True, admin_user_id=self.admin.user_id, admin_username=self.admin.username)
        self.assertTrue(user_repo.get_by_id(emp.user_id).is_active)

        # Attempt to deactivate sole admin -> must be blocked
        with self.assertRaises(ValidationError):
            self.employee_service.toggle_status(self.admin.user_id, is_active=False, admin_user_id=self.admin.user_id, admin_username=self.admin.username)


if __name__ == "__main__":
    unittest.main()

