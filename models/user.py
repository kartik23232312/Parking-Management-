"""
ParkSmart — User and Role Domain Models
=======================================
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Role:
    role_id: int
    role_name: str
    description: Optional[str] = None


@dataclass
class User:
    user_id: int
    username: str
    password_hash: str
    salt: str
    full_name: str
    role_id: int
    role_name: str
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def is_admin(self) -> bool:
        return self.role_name.lower() == "admin"

    @property
    def is_attendant(self) -> bool:
        return self.role_name.lower() in ("attendant", "employee")

