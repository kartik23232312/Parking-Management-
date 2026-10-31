"""
ParkSmart — Input Validation Module
==================================
Comprehensive input validation functions conforming to TQM Q09 (Reduce Bugs).
Prevents corrupt, malformed, or malicious data from reaching business logic or database.
"""

import re
from decimal import Decimal, InvalidOperation
from datetime import datetime
from utils.exceptions import ValidationError
from config.settings import VEHICLE_TYPES, SLOT_CATEGORIES, MIN_CAPACITY, MAX_CAPACITY

# Standard regex patterns
VEHICLE_REG_REGEX = re.compile(r"^[A-Z0-9\-\s]{4,15}$")
PHONE_REGEX = re.compile(r"^\+?[0-9]{7,15}$")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")


def validate_registration_number(reg_no: str) -> str:
    """
    Validates and normalizes vehicle registration number.
    Converts to uppercase and removes redundant whitespace.
    """
    if not reg_no or not reg_no.strip():
        raise ValidationError("Vehicle registration number cannot be empty.", field="registration_number")
    
    cleaned = re.sub(r"\s+", " ", reg_no.strip().upper())
    
    if not VEHICLE_REG_REGEX.match(cleaned):
        raise ValidationError(
            "Invalid registration number format. Must contain 4-15 alphanumeric characters.",
            field="registration_number"
        )
    return cleaned


def validate_vehicle_type(vtype: str) -> str:
    """Ensures vehicle type is supported."""
    if not vtype or not vtype.strip():
        raise ValidationError("Vehicle type must be selected.", field="vehicle_type")
    
    formatted = vtype.strip().title()
    if formatted not in VEHICLE_TYPES:
        allowed = ", ".join(VEHICLE_TYPES.keys())
        raise ValidationError(f"Invalid vehicle type '{vtype}'. Allowed types: {allowed}", field="vehicle_type")
    return formatted


def validate_phone_number(phone: str) -> str:
    """Validates customer phone number if provided (optional)."""
    if not phone or not phone.strip():
        return ""
    
    cleaned = phone.strip()
    # Remove hyphens or spaces commonly entered
    normalized = cleaned.replace(" ", "").replace("-", "")
    if not PHONE_REGEX.match(normalized):
        raise ValidationError(
            "Invalid phone number format. Must be 7 to 15 digits (optional leading +).",
            field="phone_number"
        )
    return normalized


def validate_username(username: str) -> str:
    """Validates username formatting for employee accounts."""
    if not username or not username.strip():
        raise ValidationError("Username cannot be empty.", field="username")
    
    cleaned = username.strip()
    if not USERNAME_REGEX.match(cleaned):
        raise ValidationError(
            "Username must be 3-30 characters long and contain only letters, numbers, dots, hyphens, or underscores.",
            field="username"
        )
    return cleaned


def validate_password_strength(password: str) -> str:
    """
    Validates password strength according to safety rules.
    Requires at least 6 characters with at least one letter and one number.
    """
    if not password:
        raise ValidationError("Password cannot be empty.", field="password")
    
    if len(password) < 6:
        raise ValidationError("Password must be at least 6 characters long.", field="password")
    
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    
    if not (has_letter and has_digit):
        raise ValidationError("Password must contain at least one letter and one digit.", field="password")
    
    return password


def validate_parking_fee(fee: float or str or int) -> float:
    """Ensures fee is a valid, non-negative monetary number."""
    if fee is None or str(fee).strip() == "":
        raise ValidationError("Parking fee cannot be empty.", field="fee")
    
    try:
        dec_val = Decimal(str(fee).strip())
    except (InvalidOperation, ValueError):
        raise ValidationError("Parking fee must be a valid numeric amount.", field="fee")
    
    if dec_val < Decimal("0.00"):
        raise ValidationError("Parking fee cannot be negative.", field="fee")
    
    if dec_val > Decimal("100000.00"):
        raise ValidationError("Parking fee exceeds maximum allowable threshold (100,000).", field="fee")
    
    return float(round(dec_val, 2))


def validate_capacity(capacity: int or str) -> int:
    """Validates parking slot capacity integer."""
    try:
        val = int(capacity)
    except (ValueError, TypeError):
        raise ValidationError("Capacity must be an integer.", field="capacity")
    
    if val < MIN_CAPACITY or val > MAX_CAPACITY:
        raise ValidationError(
            f"Capacity must be between {MIN_CAPACITY} and {MAX_CAPACITY} slots.",
            field="capacity"
        )
    return val


def validate_slot_category(category: str) -> str:
    """Validates that slot category matches configured categories."""
    if not category or not category.strip():
        raise ValidationError("Slot category cannot be empty.", field="category")
    
    formatted = category.strip()
    if formatted not in SLOT_CATEGORIES:
        allowed = ", ".join(SLOT_CATEGORIES.keys())
        raise ValidationError(f"Invalid category '{category}'. Allowed: {allowed}", field="category")
    return formatted

