"""Domain models for ParkSmart."""

from models.user import User, Role
from models.parking_slot import ParkingSlot
from models.vehicle_record import ParkingRecord
from models.bug_report import BugReport

__all__ = ["User", "Role", "ParkingSlot", "ParkingRecord", "BugReport"]

