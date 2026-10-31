"""
ParkSmart — Parking Pricing and Billing Calculation Service
===========================================================
Calculates parking fees with mathematical precision using Decimal,
supports individual slot rates, vehicle type multipliers, minimum charges,
and grace periods.
Complies with TQM Q09 (Reduce Bugs) by preventing floating-point rounding errors.
"""

from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Dict, Any, Optional
from database.connection import get_connection
from database.repositories import SlotRepository, SettingsRepository, AuditRepository
from utils.validators import validate_parking_fee, validate_slot_category
from utils.exceptions import ValidationError, PricingError, SlotUnavailableError
from utils.helpers import now_iso
from utils.logger import log_info, log_error
from config.settings import (
    DEFAULT_HOURLY_RATE,
    GRACE_PERIOD_MINUTES,
    MINIMUM_PARKING_FEE,
    BILLING_INTERVAL_MINUTES
)


class PricingService:
    def __init__(self, conn=None):
        self._conn = conn

    def _get_conn(self):
        if self._conn:
            return self._conn
        return get_connection()

    def get_slot_rate(self, slot_id: str) -> float:
        """Retrieves the active base hourly rate for a specific parking slot."""
        conn = self._get_conn()
        slot_repo = SlotRepository(conn)
        slot = slot_repo.get_by_id(slot_id)
        if not slot:
            raise SlotUnavailableError(f"Parking slot '{slot_id}' not found.")
        return slot.base_hourly_rate

    def get_vehicle_multiplier(self, vehicle_type: str) -> float:
        """Retrieves pricing multiplier for vehicle type from SQLite."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT multiplier FROM pricing_policies WHERE LOWER(vehicle_type) = LOWER(?) AND is_active = 1;",
            (vehicle_type.strip(),)
        )
        row = cur.fetchone()
        return float(row[0]) if row else 1.0

    def calculate_bill(
        self,
        base_hourly_rate: float,
        vehicle_type: str,
        duration_minutes: int,
        custom_grace_period: Optional[int] = None,
        custom_min_charge: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Calculates the parking bill using precise Decimal arithmetic.
        
        Billing Rules:
        1. If duration <= grace period -> Fee is ₹0.00.
        2. Billing is per hour (or fractional intervals rounded up to next full hour).
        3. Effective rate = base_hourly_rate * vehicle_type_multiplier.
        4. Subtotal = Chargeable Hours * Effective Rate.
        5. Final Fee = max(Subtotal, minimum_charge).
        """
        conn = self._get_conn()
        settings_repo = SettingsRepository(conn)

        grace_period = (
            custom_grace_period
            if custom_grace_period is not None
            else int(settings_repo.get("grace_period_minutes", str(GRACE_PERIOD_MINUTES)))
        )
        min_charge = Decimal(
            str(custom_min_charge if custom_min_charge is not None
                else settings_repo.get("minimum_charge", str(MINIMUM_PARKING_FEE)))
        )

        dec_base_rate = Decimal(str(base_hourly_rate))
        multiplier = Decimal(str(self.get_vehicle_multiplier(vehicle_type)))
        effective_hourly_rate = (dec_base_rate * multiplier).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 1. Grace Period Check
        if duration_minutes <= grace_period:
            return {
                "duration_minutes": duration_minutes,
                "chargeable_hours": 0,
                "base_hourly_rate": float(dec_base_rate),
                "vehicle_multiplier": float(multiplier),
                "effective_hourly_rate": float(effective_hourly_rate),
                "is_grace_period": True,
                "subtotal": 0.00,
                "minimum_charge": float(min_charge),
                "total_amount": 0.00,
                "billing_note": f"Exited within free grace period ({grace_period} mins)"
            }

        # 2. Hourly Billing Calculation (Ceil to nearest full hour)
        chargeable_hours = max(1, math.ceil(duration_minutes / BILLING_INTERVAL_MINUTES))
        subtotal = (Decimal(chargeable_hours) * effective_hourly_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 3. Minimum Charge Enforcement
        final_total = max(subtotal, min_charge)

        return {
            "duration_minutes": duration_minutes,
            "chargeable_hours": chargeable_hours,
            "base_hourly_rate": float(dec_base_rate),
            "vehicle_multiplier": float(multiplier),
            "effective_hourly_rate": float(effective_hourly_rate),
            "is_grace_period": False,
            "subtotal": float(subtotal),
            "minimum_charge": float(min_charge),
            "total_amount": float(final_total),
            "billing_note": f"Standard billing: {chargeable_hours} hr(s) @ ₹{effective_hourly_rate}/hr"
        }

    def update_slot_pricing(
        self,
        slot_id: str,
        new_rate: float,
        category: str,
        changed_by_user_id: int,
        username: str,
        reason: str = "Price update"
    ):
        """
        Updates an individual parking slot's rate and category.
        Validates the fee and writes an audit history entry.
        """
        valid_fee = validate_parking_fee(new_rate)
        valid_cat = validate_slot_category(category)

        conn = self._get_conn()
        slot_repo = SlotRepository(conn)
        audit_repo = AuditRepository(conn)

        slot = slot_repo.get_by_id(slot_id)
        if not slot:
            raise SlotUnavailableError(f"Slot '{slot_id}' does not exist.")

        old_rate = slot.base_hourly_rate
        slot_repo.update_rate(
            slot_id=slot_id,
            new_rate=valid_fee,
            category=valid_cat,
            changed_by_user_id=changed_by_user_id,
            reason=reason
        )

        audit_repo.log(
            action="SLOT_PRICE_UPDATED",
            module="pricing_service",
            details=f"Slot {slot_id} rate changed from ₹{old_rate:.2f} to ₹{valid_fee:.2f} ({valid_cat}) by {username}.",
            user_id=changed_by_user_id,
            username=username
        )
        conn.commit()
        log_info("pricing_service", "update_slot_pricing", f"Slot {slot_id} updated to ₹{valid_fee}")

    def get_pricing_history(self, slot_id: str = None) -> list:
        """Retrieves audit trail of pricing changes."""
        conn = self._get_conn()
        cur = conn.cursor()
        query = """SELECT h.*, u.username as changed_by_username
                   FROM slot_pricing_history h
                   JOIN users u ON h.changed_by_user_id = u.user_id"""
        params = []
        if slot_id:
            query += " WHERE h.slot_id = ?"
            params.append(slot_id)
        query += " ORDER BY h.changed_at DESC LIMIT 100;"
        cur.execute(query, tuple(params))
        return [dict(r) for r in cur.fetchall()]

