"""
ParkSmart — Helper Functions & Formatters
=========================================
Utility routines for timestamp parsing, duration formatting, and monetary display.
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from config.settings import CURRENCY_SYMBOL

ISO_FORMAT = "%Y-%m-%d %H:%M:%S"


def now_iso() -> str:
    """Returns current local time formatted as ISO string (YYYY-MM-DD HH:MM:SS)."""
    return datetime.now().strftime(ISO_FORMAT)


def parse_iso(iso_str: str) -> Optional[datetime]:
    """Parses an ISO datetime string safely."""
    if not iso_str:
        return None
    try:
        return datetime.strptime(iso_str, ISO_FORMAT)
    except ValueError:
        try:
            return datetime.fromisoformat(iso_str)
        except Exception:
            return None


def calculate_duration_minutes(start_iso: str, end_iso: str = None) -> int:
    """Calculates duration in minutes between start and end timestamps (or now if end is None)."""
    start_dt = parse_iso(start_iso)
    if not start_dt:
        return 0

    end_dt = parse_iso(end_iso) if end_iso else datetime.now()
    if not end_dt:
        end_dt = datetime.now()

    diff_seconds = (end_dt - start_dt).total_seconds()
    if diff_seconds < 0:
        return 0
    return int(diff_seconds // 60)


def format_duration(minutes: int) -> str:
    """Converts minutes into a human-readable format like '2h 15m' or '45m'."""
    if minutes < 0:
        minutes = 0
    hours = minutes // 60
    mins = minutes % 60
    if hours == 0:
        return f"{mins}m"
    return f"{hours}h {mins:02d}m"


def format_currency(amount: float or Decimal or int) -> str:
    """Formats a numeric value as currency (e.g. ₹50.00)."""
    if amount is None:
        return f"{CURRENCY_SYMBOL}0.00"
    try:
        return f"{CURRENCY_SYMBOL}{float(amount):,.2f}"
    except (ValueError, TypeError):
        return f"{CURRENCY_SYMBOL}0.00"

