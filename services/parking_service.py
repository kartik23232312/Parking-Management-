"""
ParkSmart — Parking Operations Service
======================================
Coordinates vehicle entry registration, exit processing, duration calculation,
automated billing snapshots, slot occupancy updates, and CSV record exports.
Follows TQM Q09 (Reduce Bugs).
"""

import os
import csv
from typing import Dict, Any, List, Optional
from datetime import datetime
from database.connection import get_connection
from database.repositories import (
    ParkingRecordRepository,
    SlotRepository,
    SettingsRepository,
    AuditRepository
)
from services.pricing_service import PricingService
from models.vehicle_record import ParkingRecord
from utils.validators import (
    validate_registration_number,
    validate_vehicle_type,
    validate_phone_number
)
from utils.exceptions import (
    DuplicateVehicleError,
    SlotUnavailableError,
    ValidationError,
    ParkSmartError
)
from utils.helpers import now_iso, parse_iso, calculate_duration_minutes, format_duration, format_currency
from utils.logger import log_info, log_warning, log_error
from config.settings import EXPORT_DIR, CURRENCY_SYMBOL


class ParkingService:
    def __init__(self, conn=None):
        self._conn = conn
        self.pricing_service = PricingService(conn=self._conn)

    def _get_conn(self):
        if self._conn:
            return self._conn
        return get_connection()

    # =========================================================================
    # VEHICLE ENTRY REGISTRATION
    # =========================================================================
    def register_entry(
        self,
        vehicle_number: str,
        vehicle_type: str,
        slot_id: str,
        user_id: int,
        username: str,
        customer_name: Optional[str] = None,
        customer_phone: Optional[str] = None
    ) -> ParkingRecord:
        """
        Registers a new vehicle entry.
        Validates inputs, prevents duplicate active vehicles, verifies slot availability,
        snapshots the applicable hourly rate, and sets slot status to Occupied.
        """
        clean_reg = validate_registration_number(vehicle_number)
        clean_type = validate_vehicle_type(vehicle_type)
        clean_phone = validate_phone_number(customer_phone) if customer_phone else ""
        clean_cust_name = customer_name.strip() if customer_name and customer_name.strip() else None

        conn = self._get_conn()
        record_repo = ParkingRecordRepository(conn)
        slot_repo = SlotRepository(conn)
        audit_repo = AuditRepository(conn)

        # 1. Check if vehicle is already actively parked
        active_rec = record_repo.get_active_by_vehicle(clean_reg)
        if active_rec:
            raise DuplicateVehicleError(
                f"Vehicle '{clean_reg}' is already parked in slot '{active_rec.slot_id}' since {active_rec.entry_time}."
            )

        # 2. Check slot status and availability
        slot = slot_repo.get_by_id(slot_id)
        if not slot:
            raise SlotUnavailableError(f"Slot '{slot_id}' does not exist.")
        if not slot.is_enabled:
            raise SlotUnavailableError(f"Slot '{slot_id}' is currently disabled or under maintenance.")
        if slot.status != "Available":
            raise SlotUnavailableError(f"Slot '{slot_id}' is currently '{slot.status}' and cannot be assigned.")

        # 3. Snapshot the current base hourly rate of the slot
        hourly_rate_snapshot = slot.base_hourly_rate
        entry_timestamp = now_iso()

        # 4. Create parking record in database
        record_id = record_repo.create_entry(
            vehicle_number=clean_reg,
            vehicle_type=clean_type,
            customer_name=clean_cust_name,
            customer_phone=clean_phone,
            slot_id=slot_id,
            entry_by_user_id=user_id,
            hourly_rate_applied=hourly_rate_snapshot,
            entry_time=entry_timestamp
        )

        # 5. Update slot status to Occupied
        slot_repo.update_status(slot_id, "Occupied")

        # 6. Audit Trail
        audit_repo.log(
            action="VEHICLE_ENTRY",
            module="parking_service",
            details=f"Vehicle '{clean_reg}' ({clean_type}) registered in slot '{slot_id}' by {username}.",
            user_id=user_id,
            username=username
        )
        conn.commit()
        log_info("parking_service", "register_entry", f"Vehicle {clean_reg} parked in {slot_id}")
        return record_repo.get_by_id(record_id)

    # =========================================================================
    # VEHICLE EXIT & BILLING
    # =========================================================================
    def search_active_vehicle(self, query: str) -> Optional[ParkingRecord]:
        """Searches for an active parking record by vehicle number or slot ID."""
        if not query or not query.strip():
            return None
        cleaned = query.strip()
        conn = self._get_conn()
        record_repo = ParkingRecordRepository(conn)

        # Search by registration number
        rec = record_repo.get_active_by_vehicle(cleaned)
        if rec:
            return rec

        # Search by slot ID
        rec = record_repo.get_active_by_slot(cleaned.upper())
        return rec

    def prepare_exit_summary(self, record_id: int) -> Dict[str, Any]:
        """Calculates parking duration and current billing breakdown without finalizing checkout."""
        conn = self._get_conn()
        record_repo = ParkingRecordRepository(conn)
        record = record_repo.get_by_id(record_id)
        if not record:
            raise ValidationError(f"Parking record #{record_id} not found.")

        duration_mins = calculate_duration_minutes(record.entry_time)
        bill_data = self.pricing_service.calculate_bill(
            base_hourly_rate=record.hourly_rate_applied,
            vehicle_type=record.vehicle_type,
            duration_minutes=duration_mins
        )

        return {
            "record": record,
            "duration_minutes": duration_mins,
            "duration_formatted": format_duration(duration_mins),
            "bill": bill_data
        }

    def process_exit(
        self,
        record_id: int,
        user_id: int,
        username: str,
        payment_status: str = "Paid",
        notes: str = None
    ) -> Dict[str, Any]:
        """
        Finalizes vehicle exit:
        1. Computes final duration and fee.
        2. Generates unique sequential receipt ID.
        3. Releases slot back to Available.
        4. Saves exit record and audit log.
        5. Generates printable text receipt.
        """
        conn = self._get_conn()
        record_repo = ParkingRecordRepository(conn)
        slot_repo = SlotRepository(conn)
        audit_repo = AuditRepository(conn)

        record = record_repo.get_by_id(record_id)
        if not record:
            raise ValidationError(f"Parking record #{record_id} not found.")
        if not record.is_currently_parked:
            raise ValidationError(f"Vehicle '{record.vehicle_number}' has already checked out.")

        exit_time = now_iso()
        duration_mins = calculate_duration_minutes(record.entry_time, exit_time)
        bill = self.pricing_service.calculate_bill(
            base_hourly_rate=record.hourly_rate_applied,
            vehicle_type=record.vehicle_type,
            duration_minutes=duration_mins
        )
        total_amount = bill["total_amount"]
        receipt_number = f"REC-{datetime.now().strftime('%Y%m%d')}-{record_id:04d}"

        # 1. Update parking record
        record_repo.complete_exit(
            record_id=record_id,
            exit_time=exit_time,
            exit_by_user_id=user_id,
            duration_minutes=duration_mins,
            total_amount=total_amount,
            receipt_number=receipt_number,
            payment_status=payment_status
        )

        # 2. Release parking slot back to Available
        slot_repo.update_status(record.slot_id, "Available")

        # 3. Audit trail
        audit_repo.log(
            action="VEHICLE_EXIT",
            module="parking_service",
            details=f"Vehicle '{record.vehicle_number}' exited from slot '{record.slot_id}'. Duration: {format_duration(duration_mins)}, Fee: {CURRENCY_SYMBOL}{total_amount:.2f}, Receipt: {receipt_number}.",
            user_id=user_id,
            username=username
        )
        conn.commit()
        log_info("parking_service", "process_exit", f"Vehicle {record.vehicle_number} exited. Receipt: {receipt_number}")

        # 4. Generate formatted text receipt
        receipt_text = self._generate_receipt_text(
            record=record,
            exit_time=exit_time,
            duration_mins=duration_mins,
            bill=bill,
            receipt_number=receipt_number,
            cashier_name=username
        )

        return {
            "success": True,
            "record_id": record_id,
            "vehicle_number": record.vehicle_number,
            "slot_id": record.slot_id,
            "exit_time": exit_time,
            "duration_minutes": duration_mins,
            "duration_formatted": format_duration(duration_mins),
            "total_amount": total_amount,
            "receipt_number": receipt_number,
            "receipt_text": receipt_text
        }

    def _generate_receipt_text(
        self,
        record: ParkingRecord,
        exit_time: str,
        duration_mins: int,
        bill: dict,
        receipt_number: str,
        cashier_name: str
    ) -> str:
        """Constructs a clean, professional monospaced thermal receipt."""
        divider = "----------------------------------------"
        receipt = [
            "========================================",
            "        PARKSMART PARKING SYSTEM        ",
            "       Official Parking Receipt         ",
            "========================================",
            f"Receipt No  : {receipt_number}",
            f"Date & Time : {exit_time}",
            f"Cashier     : {cashier_name}",
            divider,
            f"Vehicle No  : {record.vehicle_number}",
            f"Vehicle Type: {record.vehicle_type}",
            f"Slot Number : {record.slot_id}",
            f"Entry Time  : {record.entry_time}",
            f"Exit Time   : {exit_time}",
            f"Duration    : {format_duration(duration_mins)} ({duration_mins} mins)",
            divider,
            f"Base Rate   : {CURRENCY_SYMBOL}{record.hourly_rate_applied:.2f}/hr",
            f"Multiplier  : {bill['vehicle_multiplier']:.1f}x",
            f"Hours Billed: {bill['chargeable_hours']} hr(s)",
            f"Subtotal    : {CURRENCY_SYMBOL}{bill['subtotal']:.2f}",
        ]
        if bill["is_grace_period"]:
            receipt.append("Grace Period: APPLIED (Free Exit)")
        receipt.extend([
            divider,
            f"TOTAL PAID  : {CURRENCY_SYMBOL}{bill['total_amount']:.2f}",
            divider,
            "     Thank you for parking with us!     ",
            "       Drive Safely & Have a Day!       ",
            "========================================"
        ])
        return "\n".join(receipt)

    # =========================================================================
    # DASHBOARD AGGREGATED METRICS
    # =========================================================================
    def get_dashboard_metrics(self) -> Dict[str, Any]:
        """Gathers real-time statistics directly from SQLite for dashboard rendering."""
        conn = self._get_conn()
        slot_repo = SlotRepository(conn)
        record_repo = ParkingRecordRepository(conn)

        counts = slot_repo.count_by_status()
        total_slots = sum(c for k, c in counts.items() if k != "Disabled")
        available = counts.get("Available", 0)
        occupied = counts.get("Occupied", 0)
        reserved = counts.get("Reserved", 0)
        maintenance = counts.get("Maintenance", 0) + counts.get("Disabled", 0)

        occupancy_pct = (occupied / total_slots * 100) if total_slots > 0 else 0.0

        today_stats = record_repo.count_today_stats()
        recent_records = record_repo.list_records(limit=8)

        return {
            "total_slots": total_slots,
            "available_slots": available,
            "occupied_slots": occupied,
            "reserved_slots": reserved,
            "maintenance_slots": maintenance,
            "occupancy_percentage": round(occupancy_pct, 1),
            "entries_today": today_stats["entries_today"],
            "exits_today": today_stats["exits_today"],
            "revenue_today": today_stats["revenue_today"],
            "recent_records": recent_records
        }

    # =========================================================================
    # CSV DATA EXPORT
    # =========================================================================
    def export_records_to_csv(
        self,
        filepath: str = None,
        status_filter: str = "all",
        vehicle_search: str = ""
    ) -> str:
        """Exports parking records to CSV format with UTF-8 encoding."""
        conn = self._get_conn()
        record_repo = ParkingRecordRepository(conn)
        records = record_repo.list_records(
            status_filter=status_filter,
            vehicle_search=vehicle_search,
            limit=5000
        )

        target_path = filepath
        if not target_path:
            os.makedirs(EXPORT_DIR, exist_ok=True)
            filename = f"parking_records_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            target_path = str(EXPORT_DIR / filename)

        with open(target_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Record ID",
                "Vehicle Number",
                "Vehicle Type",
                "Slot ID",
                "Entry Time",
                "Exit Time",
                "Duration (Minutes)",
                "Hourly Rate (INR)",
                "Total Amount (INR)",
                "Payment Status",
                "Receipt Number",
                "Customer Name",
                "Customer Phone",
                "Entry Attendant",
                "Exit Attendant"
            ])
            for r in records:
                writer.writerow([
                    r.record_id,
                    r.vehicle_number,
                    r.vehicle_type,
                    r.slot_id,
                    r.entry_time,
                    r.exit_time or "Active",
                    r.total_duration_minutes if r.total_duration_minutes is not None else "",
                    r.hourly_rate_applied,
                    r.total_amount if r.total_amount is not None else "",
                    r.payment_status,
                    r.receipt_number or "",
                    r.customer_name or "",
                    r.customer_phone or "",
                    r.entry_by_username or "",
                    r.exit_by_username or ""
                ])

        log_info("parking_service", "export_records_to_csv", f"Exported {len(records)} records to {target_path}")
        return target_path

