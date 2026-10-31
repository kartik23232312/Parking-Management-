"""
ParkSmart — Custom Exception Hierarchy
======================================
Custom domain exceptions for TQM Q09 (Reduce Bugs).
Ensures explicit, granular error handling instead of generic catch-alls.
"""

class ParkSmartError(Exception):
    """Base class for all domain-specific application errors."""
    def __init__(self, message: str, code: str = "ERR_GENERAL"):
        super().__init__(message)
        self.message = message
        self.code = code

    def __str__(self):
        return f"[{self.code}] {self.message}"


class ValidationError(ParkSmartError):
    """Raised when user input fails boundary, format, or sanity checks."""
    def __init__(self, message: str, field: str = None):
        super().__init__(message, code="ERR_VALIDATION")
        self.field = field


class AuthenticationError(ParkSmartError):
    """Raised when authentication fails (invalid credentials, inactive account)."""
    def __init__(self, message: str = "Invalid username or password"):
        super().__init__(message, code="ERR_AUTH")


class PermissionDeniedError(ParkSmartError):
    """Raised when an unauthorized user attempts an admin-only operation."""
    def __init__(self, message: str = "Access denied: Administrator privileges required"):
        super().__init__(message, code="ERR_PERMISSION")


class SlotUnavailableError(ParkSmartError):
    """Raised when requested parking slot is occupied, disabled, or non-existent."""
    def __init__(self, message: str = "Selected parking slot is unavailable"):
        super().__init__(message, code="ERR_SLOT_UNAVAILABLE")


class DuplicateVehicleError(ParkSmartError):
    """Raised when a vehicle with active parking tries to enter again."""
    def __init__(self, message: str = "This vehicle is already registered as actively parked"):
        super().__init__(message, code="ERR_DUPLICATE_VEHICLE")


class CapacityError(ParkSmartError):
    """Raised when capacity cannot be changed (e.g. shrinking below occupied slots)."""
    def __init__(self, message: str):
        super().__init__(message, code="ERR_CAPACITY")


class PricingError(ParkSmartError):
    """Raised when parking fee or rate is invalid or negative."""
    def __init__(self, message: str):
        super().__init__(message, code="ERR_PRICING")


class DatabaseError(ParkSmartError):
    """Raised when a database integrity or operational error occurs."""
    def __init__(self, message: str, original_error: Exception = None):
        super().__init__(message, code="ERR_DATABASE")
        self.original_error = original_error

