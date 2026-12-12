"""
ParkSmart — Parking Slot Domain Model
====================================
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ParkingSlot:
    slot_id: str
    slot_number: int
    category: str
    base_hourly_rate: float
    status: str = "Available"
    is_enabled: bool = True
    updated_at: Optional[str] = None
    floor_id: int = 1
    floor_code: Optional[str] = None
    floor_name: Optional[str] = None

    @property
    def is_available(self) -> bool:
        return self.status == "Available" and self.is_enabled

    @property
    def is_occupied(self) -> bool:
        return self.status == "Occupied"

    @property
    def is_reserved(self) -> bool:
        return self.status == "Reserved"

    @property
    def is_maintenance(self) -> bool:
        return self.status == "Maintenance" or not self.is_enabled

