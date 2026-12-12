"""
ParkSmart — Building Floor Domain Model
=======================================
Represents a parking level/floor inside a multi-floor parking building.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Floor:
    floor_id: int
    floor_code: str
    floor_name: str
    floor_number: int
    description: Optional[str] = None
    is_active: bool = True
    created_at: Optional[str] = None
