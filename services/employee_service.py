"""
ParkSmart — Employee Management Service
=======================================
Admin-controlled employee account provisioning, credential resets,
activity metrics, and account status management.
Complies with TQM Q09 (Reduce Bugs).
"""

from typing import List, Dict, Any, Optional
from database.connection import get_connection
from database.repositories import UserRepository, AuditRepository
from models.user import User
from utils.security import hash_password, generate_salt
from utils.validators import validate_username, validate_password_strength
from utils.exceptions import ValidationError, PermissionDeniedError, ParkSmartError
from utils.helpers import now_iso
from utils.logger import log_info, log_warning


class EmployeeService:
    def __init__(self, conn=None):
        self._conn = conn

    def _get_conn(self):
        if self._conn:
            return self._conn
        return get_connection()

    def create_employee(
        self,
        username: str,
        password: str,
        full_name: str,
        role_name: str = "Attendant",
        admin_user_id: int = 1,
        admin_username: str = "Admin"
    ) -> User:
        """Creates a new employee account with validated credentials and audit record."""
        valid_user = validate_username(username)
        valid_pwd = validate_password_strength(password)
        clean_name = full_name.strip() if full_name and full_name.strip() else "Employee"

        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        # Check duplicate username
        existing = user_repo.get_by_username(valid_user)
        if existing:
            raise ValidationError(f"Username '{valid_user}' is already taken.", field="username")

        role_id = 1 if role_name.lower() == "admin" else 2

        salt = generate_salt()
        pwd_hash = hash_password(valid_pwd, salt)

        user_id = user_repo.create(
            username=valid_user,
            password_hash=pwd_hash,
            salt=salt,
            full_name=clean_name,
            role_id=role_id
        )

        audit_repo.log(
            action="EMPLOYEE_CREATED",
            module="employee_service",
            details=f"Employee '{valid_user}' ({role_name}) created by {admin_username}.",
            user_id=admin_user_id,
            username=admin_username
        )
        conn.commit()
        log_info("employee_service", "create_employee", f"User {valid_user} created")
        return user_repo.get_by_id(user_id)

    def reset_password(
        self,
        user_id: int,
        new_password: str,
        admin_user_id: int,
        admin_username: str
    ):
        """Resets an employee password with strength verification and audit log."""
        valid_pwd = validate_password_strength(new_password)
        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        target = user_repo.get_by_id(user_id)
        if not target:
            raise ValidationError("Target employee does not exist.")

        salt = generate_salt()
        pwd_hash = hash_password(valid_pwd, salt)
        user_repo.update_password(user_id, pwd_hash, salt)

        audit_repo.log(
            action="PASSWORD_RESET_ADMIN",
            module="employee_service",
            details=f"Password for employee '{target.username}' reset by {admin_username}.",
            user_id=admin_user_id,
            username=admin_username
        )
        conn.commit()
        log_info("employee_service", "reset_password", f"Password reset for {target.username}")

    def toggle_status(
        self,
        user_id: int,
        is_active: bool,
        admin_user_id: int,
        admin_username: str
    ):
        """Activates or deactivates an account with protection against locking out the last admin."""
        conn = self._get_conn()
        user_repo = UserRepository(conn)
        audit_repo = AuditRepository(conn)

        target = user_repo.get_by_id(user_id)
        if not target:
            raise ValidationError("Target employee does not exist.")

        # Safety check: Protect the only active admin
        if not is_active and target.is_admin:
            active_admins = user_repo.count_active_admins()
            if active_admins <= 1:
                raise ValidationError("Cannot deactivate this account: It is the only active Administrator.")

        user_repo.set_active_status(user_id, is_active)
        status_word = "activated" if is_active else "deactivated"

        audit_repo.log(
            action="EMPLOYEE_STATUS_CHANGE",
            module="employee_service",
            details=f"Account '{target.username}' {status_word} by {admin_username}.",
            user_id=admin_user_id,
            username=admin_username
        )
        conn.commit()
        log_info("employee_service", "toggle_status", f"User {target.username} {status_word}")

    def list_employees_with_stats(self) -> List[Dict[str, Any]]:
        """Returns all employees with performance stats (entries registered, exits handled)."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """SELECT u.user_id, u.username, u.full_name, r.role_name, u.is_active, u.created_at,
                      (SELECT COUNT(*) FROM parking_records WHERE entry_by_user_id = u.user_id) as entries_count,
                      (SELECT COUNT(*) FROM parking_records WHERE exit_by_user_id = u.user_id) as exits_count
               FROM users u
               JOIN roles r ON u.role_id = r.role_id
               ORDER BY u.role_id ASC, u.username ASC;"""
        )
        return [dict(r) for r in cur.fetchall()]

