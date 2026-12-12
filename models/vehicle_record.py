"""
ParkSmart — Parking Record Domain Model
======================================
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ParkingRecord:
    record_id: int
    vehicle_number: str
    vehicle_type: str
    customer_name: Optional[str]
    customer_phone: Optional[str]
    slot_id: str
    entry_time: str
    exit_time: Optional[str]
    entry_by_user_id: int
    exit_by_user_id: Optional[int]
    hourly_rate_applied: float
    total_duration_minutes: Optional[int] = None
    total_amount: Optional[float] = None
    payment_status: str = "Pending"
    receipt_number: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool = True
    entry_by_username: Optional[str] = None
    exit_by_username: Optional[str] = None
    floor_name: Optional[str] = None

    @property
    def is_currently_parked(self) -> bool:
        return self.is_active and self.exit_time is None

