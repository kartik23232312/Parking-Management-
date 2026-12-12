"""
ParkSmart — Authentication & Session Service
============================================
Handles user authentication, PBKDF2 password verification, role-based
authorization enforcement, session state, and first-run administrator setup.
Complies with TQM Q09 (Reduce Bugs) by preventing privilege escalation
at the service/backend level.
"""

from typing import Optional
from models.user import User
from database.repositories import UserRepository, AuditRepository
from database.connection import get_connection
from utils.security import hash_password, verify_password, generate_salt
from utils.validators import validate_username, validate_password_strength
from utils.exceptions import (
    AuthenticationError,
    PermissionDeniedError,
    ValidationError
)
from utils.logger import log_info, log_warning, log_error
from utils.helpers import now_iso


class SessionManager:
    """Manages the current active user session in-memory."""
    def __init__(self):
        self._current_user: Optional[User] = None
        self._login_time: Optional[str] = None

    @property
    def current_user(self) -> Optional[User]:
        return self._current_user

    @property
    def is_authenticated(self) -> bool:
        return self._current_user is not None and self._current_user.is_active

    @property
    def is_admin(self) -> bool:
        return self.is_authenticated and self._current_user.is_admin

    @property
    def is_attendant(self) -> bool:
        return self.is_authenticated and (self._current_user.is_attendant or self._current_user.is_admin)

    def set_user(self, user: User):
        self._current_user = user
        self._login_time = now_iso()

    def clear(self):
        self._current_user = None
        self._login_time = None


class AuthService:
    """Authentication and Authorization Service."""
    def __init__(self, conn=None):
        self._conn = conn
        self.session = SessionManager()

    def _get_conn(self):
        """Returns provided connection or creates a new connection."""
        if self._conn:
            return self._conn
        return get_connection()

    def is_first_run(self) -> bool:
        """Returns True if no administrator accounts exist yet in the database."""
        conn = self._get_conn()
        user_repo = UserRepository(conn)
        return user_repo.count_active_admins() == 0

    def setup_initial_admin(self, username: str, password: str, full_name: str) -> User:
        """
        Creates the first administrator account during the initial application setup.
        Validates username and password strength, hashes password with PBKDF2, and writes an audit log.
        """
        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        if not self.is_first_run():
            raise PermissionDeniedError("Initial setup is already completed. Administrator account exists.")

        valid_username = validate_username(username)
        valid_password = validate_password_strength(password)
        clean_name = full_name.strip() if full_name and full_name.strip() else "System Administrator"

        salt = generate_salt()
        pwd_hash = hash_password(valid_password, salt)

        user_id = user_repo.create(
            username=valid_username,
            password_hash=pwd_hash,
            salt=salt,
            full_name=clean_name,
            role_id=1  # 1 is Admin
        )
        audit_repo.log(
            action="INITIAL_ADMIN_SETUP",
            module="auth_service",
            details=f"Initial administrator account '{valid_username}' created successfully.",
            user_id=user_id,
            username=valid_username
        )
        conn.commit()
        log_info("auth_service", "setup_initial_admin", f"Initial administrator '{valid_username}' created.")
        return user_repo.get_by_id(user_id)

    def login(self, username: str, password: str) -> User:
        """
        Authenticates a user by username and password.
        Establishes an in-memory session upon success.
        Logs all login attempts (success and failure) to the audit trail.
        """
        if not username or not username.strip():
            raise ValidationError("Username cannot be empty.", field="username")
        if not password:
            raise ValidationError("Password cannot be empty.", field="password")

        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        user = user_repo.get_by_username(username.strip())
        if not user:
            audit_repo.log(
                action="LOGIN_FAILED",
                module="auth_service",
                details=f"Login attempt failed: Username '{username.strip()}' does not exist.",
                username=username.strip()
            )
            conn.commit()
            log_warning("auth_service", "login", f"Failed login for non-existent user '{username}'.")
            raise AuthenticationError("Invalid username or password.")

        if not user.is_active:
            audit_repo.log(
                action="LOGIN_BLOCKED",
                module="auth_service",
                details=f"Login blocked: Account '{user.username}' is deactivated.",
                user_id=user.user_id,
                username=user.username
            )
            conn.commit()
            log_warning("auth_service", "login", f"Deactivated user '{user.username}' attempted login.")
            raise AuthenticationError("Account is inactive. Please contact your administrator.")

        if not verify_password(password, user.password_hash, user.salt):
            audit_repo.log(
                action="LOGIN_FAILED",
                module="auth_service",
                details=f"Login attempt failed: Incorrect password for user '{user.username}'.",
                user_id=user.user_id,
                username=user.username
            )
            conn.commit()
            log_warning("auth_service", "login", f"Failed password for user '{user.username}'.")
            raise AuthenticationError("Invalid username or password.")

        # Success
        self.session.set_user(user)
        audit_repo.log(
            action="LOGIN_SUCCESS",
            module="auth_service",
            details=f"User '{user.username}' ({user.role_name}) logged in successfully.",
            user_id=user.user_id,
            username=user.username
        )
        conn.commit()
        log_info("auth_service", "login", f"User '{user.username}' authenticated successfully.")
        return user

    def logout(self):
        """Terminates the active user session and records the logout in the audit log."""
        current_user = self.session.current_user
        if current_user:
            conn = self._get_conn()
            audit_repo = AuditRepository(conn)
            audit_repo.log(
                action="LOGOUT",
                module="auth_service",
                details=f"User '{current_user.username}' logged out.",
                user_id=current_user.user_id,
                username=current_user.username
            )
            conn.commit()
            log_info("auth_service", "logout", f"User '{current_user.username}' logged out.")
        self.session.clear()

    def require_admin(self):
        """
        Enforces backend permission check.
        Raises PermissionDeniedError if the current user is not an active Admin.
        """
        if not self.session.is_authenticated:
            raise PermissionDeniedError("Authentication required. Please log in.")
        if not self.session.is_admin:
            current_role = self.session.current_user.role_name if self.session.current_user else "Unknown"
            raise PermissionDeniedError(
                f"Access denied: Operation requires Administrator privileges. Current role: '{current_role}'."
            )

    def require_attendant_or_admin(self):
        """Ensures that at least an authenticated user (attendant or admin) is active."""
        if not self.session.is_authenticated:
            raise PermissionDeniedError("Authentication required. Please log in.")

    def require_attendant_only(self):
        """
        Enforces strict separation of duties: Vehicle entry/exit operations
        are restricted to Attendants only; Administrators cannot perform them.
        """
        if not self.session.is_authenticated:
            raise PermissionDeniedError("Authentication required. Please log in.")
        if self.session.is_admin:
            raise PermissionDeniedError(
                "Access denied: Administrators cannot perform vehicle entry or exit operations. Please use an Attendant account."
            )

    def change_password(self, user_id: int, current_password: str, new_password: str):
        """
        Changes a user's password.
        Users can change their own password by providing current password.
        Admins can reset any user's password without providing the old password.
        """
        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        target_user = user_repo.get_by_id(user_id)
        if not target_user:
            raise ValidationError("Target user does not exist.")

        # Permission check
        is_self = self.session.current_user and self.session.current_user.user_id == user_id
        is_admin = self.session.is_admin

        if not is_self and not is_admin:
            raise PermissionDeniedError("You do not have permission to change this user's password.")

        # If user is changing own password, verify old password
        if is_self and not is_admin:
            if not verify_password(current_password, target_user.password_hash, target_user.salt):
                raise ValidationError("Current password is incorrect.", field="current_password")

        valid_new = validate_password_strength(new_password)
        new_salt = generate_salt()
        new_hash = hash_password(valid_new, new_salt)

        user_repo.update_password(user_id, new_hash, new_salt)
        actor_name = self.session.current_user.username if self.session.current_user else "System"
        audit_repo.log(
            action="PASSWORD_CHANGED",
            module="auth_service",
            details=f"Password updated for user '{target_user.username}' by '{actor_name}'.",
            user_id=self.session.current_user.user_id if self.session.current_user else None,
            username=actor_name
        )
        conn.commit()
        log_info("auth_service", "change_password", f"Password changed for user {target_user.username}.")

    def set_user_active_status(self, user_id: int, is_active: bool):
        """
        Activates or deactivates an employee account.
        Enforces critical safety rule: An administrator cannot deactivate
        the only active administrator account.
        """
        self.require_admin()
        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        target_user = user_repo.get_by_id(user_id)
        if not target_user:
            raise ValidationError("User not found.")

        # Safety rule: Prevent deactivating the last active administrator
        if not is_active and target_user.is_admin:
            active_admins = user_repo.count_active_admins()
            if active_admins <= 1:
                raise ValidationError(
                    "Cannot deactivate this account: It is the only active Administrator account in the system."
                )

        user_repo.set_active_status(user_id, is_active)
        status_str = "activated" if is_active else "deactivated"
        audit_repo.log(
            action="USER_STATUS_CHANGE",
            module="auth_service",
            details=f"User '{target_user.username}' {status_str} by admin '{self.session.current_user.username}'.",
            user_id=self.session.current_user.user_id,
            username=self.session.current_user.username
        )
        conn.commit()
        log_info("auth_service", "set_user_active_status", f"User {target_user.username} {status_str}.")

