"""
ParkSmart — Authentication Service Unit Tests
=============================================
Verifies first-run setup, authentication flow, session state,
backend role enforcement, and safety protections against deactivating the last admin.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
from database.connection import get_connection
from database.schema import initialize_database
from services.auth_service import AuthService
from database.repositories import UserRepository
from utils.exceptions import (
    AuthenticationError,
    PermissionDeniedError,
    ValidationError
)


class TestAuthService(unittest.TestCase):
    def setUp(self):
        """Creates an in-memory database and initializes schema."""
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.auth = AuthService(conn=self.conn)

    def tearDown(self):
        self.conn.close()

    def test_first_run_and_initial_admin_setup(self):
        """Verifies first-run detection and initial admin setup."""
        self.assertTrue(self.auth.is_first_run())

        # Setup admin
        admin = self.auth.setup_initial_admin("superadmin", "AdminPass123", "Chief Administrator")
        self.assertIsNotNone(admin)
        self.assertEqual(admin.username, "superadmin")
        self.assertEqual(admin.role_name, "Admin")
        self.assertTrue(admin.is_admin)

        # First run should now be False
        self.assertFalse(self.auth.is_first_run())

        # Trying to run setup again should be rejected
        with self.assertRaises(PermissionDeniedError):
            self.auth.setup_initial_admin("anotheradmin", "AdminPass123", "Another")

    def test_initial_admin_setup_weak_password_rejected(self):
        """Verifies that weak passwords are fundamentally rejected during initial setup."""
        with self.assertRaises(ValidationError):
            self.auth.setup_initial_admin("admin", "123", "Admin")  # too short

    def test_login_success_and_logout(self):
        """Verifies login establishes session and logout clears it."""
        self.auth.setup_initial_admin("john_admin", "Password123", "John")

        # Login
        user = self.auth.login("john_admin", "Password123")
        self.assertEqual(user.username, "john_admin")
        self.assertTrue(self.auth.session.is_authenticated)
        self.assertTrue(self.auth.session.is_admin)

        # Logout
        self.auth.logout()
        self.assertFalse(self.auth.session.is_authenticated)
        self.assertIsNone(self.auth.session.current_user)

    def test_login_failure_scenarios(self):
        """Verifies login failure for wrong password and non-existent username."""
        self.auth.setup_initial_admin("john_admin", "Password123", "John")

        # Wrong password
        with self.assertRaises(AuthenticationError):
            self.auth.login("john_admin", "WrongPass123")

        # Non-existent username
        with self.assertRaises(AuthenticationError):
            self.auth.login("non_existent_user", "Password123")

    def test_inactive_account_cannot_login(self):
        """Verifies deactivated accounts are blocked from logging in."""
        self.auth.setup_initial_admin("master_admin", "Password123", "Master")
        user_repo = UserRepository(self.conn)
        # Create an attendant
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("AttendantPass123", salt)
        attendant_id = user_repo.create("attendant_bob", pwd_hash, salt, "Bob Attendant", 2)
        user_repo.set_active_status(attendant_id, is_active=False)
        self.conn.commit()

        with self.assertRaises(AuthenticationError):
            self.auth.login("attendant_bob", "AttendantPass123")

    def test_role_permission_enforcement(self):
        """Verifies that require_admin blocks non-admins at the service layer."""
        self.auth.setup_initial_admin("master_admin", "Password123", "Master")
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("AttendantPass123", salt)
        user_repo.create("attendant_bob", pwd_hash, salt, "Bob Attendant", 2)
        self.conn.commit()

        # Login as attendant
        self.auth.login("attendant_bob", "AttendantPass123")
        self.assertTrue(self.auth.session.is_authenticated)
        self.assertFalse(self.auth.session.is_admin)

        # Service-layer enforcement
        with self.assertRaises(PermissionDeniedError):
            self.auth.require_admin()

    def test_prevent_deactivating_only_admin(self):
        """Verifies the critical safety rule: The only active admin cannot be deactivated."""
        admin = self.auth.setup_initial_admin("solo_admin", "Password123", "Solo")
        self.auth.login("solo_admin", "Password123")

        # Attempting to deactivate itself when it's the only admin
        with self.assertRaises(ValidationError):
            self.auth.set_user_active_status(admin.user_id, is_active=False)


if __name__ == "__main__":
    unittest.main()

