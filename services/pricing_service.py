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
    DEFAULT_SLOT_CATEGORY,
    GRACE_PERIOD_MINUTES,
    MINIMUM_PARKING_FEE,
    BILLING_INTERVAL_MINUTES,
    VEHICLE_HOURLY_RATES,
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

    def get_vehicle_hourly_rate(self, vehicle_type: str) -> float:
        """Retrieves the direct hourly parking rate for the given vehicle type."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(pricing_policies);")
        cols = {r[1] for r in cur.fetchall()}
        if "hourly_rate" in cols:
            cur.execute(
                "SELECT hourly_rate FROM pricing_policies WHERE LOWER(vehicle_type) = LOWER(?) AND is_active = 1;",
                (vehicle_type.strip(),),
            )
            row = cur.fetchone()
            if row and row[0] is not None:
                return float(row[0])
        clean_type = vehicle_type.strip().title()
        if clean_type in VEHICLE_HOURLY_RATES:
            return float(VEHICLE_HOURLY_RATES[clean_type])
        return round(DEFAULT_HOURLY_RATE * self.get_vehicle_multiplier(vehicle_type), 2)

    def get_all_vehicle_rates(self) -> Dict[str, float]:
        """Returns active {vehicle_type: hourly_rate} mapping."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(pricing_policies);")
        cols = {r[1] for r in cur.fetchall()}
        if "hourly_rate" in cols:
            cur.execute(
                "SELECT vehicle_type, hourly_rate FROM pricing_policies WHERE is_active = 1 ORDER BY policy_id ASC;"
            )
            return {r["vehicle_type"]: float(r["hourly_rate"]) for r in cur.fetchall()}
        return dict(VEHICLE_HOURLY_RATES)

    def calculate_vehicle_bill(
        self,
        hourly_rate: float,
        vehicle_type: str,
        duration_minutes: int,
        custom_grace_period: Optional[int] = None,
        custom_min_charge: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Calculates parking charges strictly from the vehicle type's hourly rate
        (no slot category premiums) using Decimal arithmetic.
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

        dec_rate = Decimal(str(hourly_rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        if duration_minutes <= grace_period:
            return {
                "duration_minutes": duration_minutes,
                "chargeable_hours": 0,
                "vehicle_type": vehicle_type,
                "base_hourly_rate": float(dec_rate),
                "vehicle_multiplier": 1.0,
                "effective_hourly_rate": float(dec_rate),
                "is_grace_period": True,
                "subtotal": 0.00,
                "minimum_charge": float(min_charge),
                "total_amount": 0.00,
                "billing_note": f"Exited within free grace period ({grace_period} mins)",
            }

        chargeable_hours = max(1, math.ceil(duration_minutes / BILLING_INTERVAL_MINUTES))
        subtotal = (Decimal(chargeable_hours) * dec_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        final_total = max(subtotal, min_charge)

        return {
            "duration_minutes": duration_minutes,
            "chargeable_hours": chargeable_hours,
            "vehicle_type": vehicle_type,
            "base_hourly_rate": float(dec_rate),
            "vehicle_multiplier": 1.0,
            "effective_hourly_rate": float(dec_rate),
            "is_grace_period": False,
            "subtotal": float(subtotal),
            "minimum_charge": float(min_charge),
            "total_amount": float(final_total),
            "billing_note": f"{vehicle_type} tariff: {chargeable_hours} hr(s) @ ₹{dec_rate}/hr",
        }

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

    def get_billing_rules(self) -> Dict[str, Any]:
        """Returns configurable billing parameters and vehicle-type hourly rates."""
        conn = self._get_conn()
        settings_repo = SettingsRepository(conn)
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(pricing_policies);")
        cols = {r[1] for r in cur.fetchall()}
        if "hourly_rate" in cols:
            cur.execute(
                "SELECT vehicle_type, hourly_rate, multiplier, is_active FROM pricing_policies ORDER BY policy_id ASC;"
            )
            policies = [dict(r) for r in cur.fetchall()]
        else:
            cur.execute(
                "SELECT vehicle_type, multiplier, is_active FROM pricing_policies ORDER BY policy_id ASC;"
            )
            policies = []
            for r in cur.fetchall():
                d = dict(r)
                d["hourly_rate"] = VEHICLE_HOURLY_RATES.get(d["vehicle_type"], DEFAULT_HOURLY_RATE)
                policies.append(d)

        return {
            "grace_period_minutes": int(settings_repo.get("grace_period_minutes", str(GRACE_PERIOD_MINUTES))),
            "minimum_charge": float(settings_repo.get("minimum_charge", str(MINIMUM_PARKING_FEE))),
            "vehicle_policies": policies,
        }

    def update_billing_rules(
        self,
        grace_period_minutes: int,
        minimum_charge: float,
        vehicle_rates: Optional[Dict[str, float]] = None,
        multipliers: Optional[Dict[str, float]] = None,
        admin_user_id: int = 1,
        username: str = "Admin",
    ) -> Dict[str, Any]:
        """Allows Admin to update system billing parameters and per-vehicle hourly rates."""
        try:
            grace_val = int(grace_period_minutes)
        except (TypeError, ValueError):
            raise ValidationError("Grace period must be an integer number of minutes.", field="grace_period_minutes")
        if grace_val < 0 or grace_val > 180:
            raise ValidationError("Grace period must be between 0 and 180 minutes.", field="grace_period_minutes")

        min_fee_val = validate_parking_fee(minimum_charge)

        conn = self._get_conn()
        settings_repo = SettingsRepository(conn)
        audit_repo = AuditRepository(conn)
        cur = conn.cursor()

        settings_repo.set("grace_period_minutes", str(grace_val), "Free parking grace period")
        settings_repo.set("minimum_charge", f"{min_fee_val:.2f}", "Minimum chargeable parking fee")

        if vehicle_rates:
            for vtype, raw_rate in vehicle_rates.items():
                valid_rate = validate_parking_fee(raw_rate)
                mult = round(valid_rate / DEFAULT_HOURLY_RATE, 4) if DEFAULT_HOURLY_RATE else 1.0
                cur.execute(
                    "UPDATE pricing_policies SET hourly_rate = ?, multiplier = ? WHERE LOWER(vehicle_type) = LOWER(?);",
                    (valid_rate, mult, vtype.strip()),
                )

        if multipliers and not vehicle_rates:
            for vtype, raw_mult in multipliers.items():
                try:
                    dec_m = Decimal(str(raw_mult))
                except Exception:
                    raise ValidationError(f"Invalid multiplier for '{vtype}'.", field="multipliers")
                if dec_m <= Decimal("0") or dec_m > Decimal("10"):
                    raise ValidationError(
                        f"Multiplier for '{vtype}' must be > 0 and <= 10.", field="multipliers"
                    )
                mult_val = float(dec_m.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                derived_rate = round(DEFAULT_HOURLY_RATE * mult_val, 2)
                cur.execute(
                    "UPDATE pricing_policies SET multiplier = ?, hourly_rate = ? WHERE LOWER(vehicle_type) = LOWER(?);",
                    (mult_val, derived_rate, vtype.strip()),
                )

        audit_repo.log(
            action="BILLING_RULES_UPDATED",
            module="pricing_service",
            details=f"Vehicle pricing & billing rules updated (grace={grace_val}m, min_fee=₹{min_fee_val:.2f}) by {username}.",
            user_id=admin_user_id,
            username=username,
        )
        conn.commit()
        log_info("pricing_service", "update_billing_rules", f"Billing rules updated by {username}")
        return self.get_billing_rules()

