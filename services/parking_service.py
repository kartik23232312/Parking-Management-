"""
ParkSmart — Parking Operations Service
======================================
Coordinates vehicle entry registration, exit processing, duration calculation,
automated billing snapshots, slot occupancy updates, and CSV record exports.
Follows TQM Q09 (Reduce Bugs).
"""

import os
import csv
import html
from typing import Dict, Any, List, Optional
from datetime import datetime
from database.connection import get_connection
from database.repositories import (
    ParkingRecordRepository,
    SlotRepository,
    FloorRepository,
    UserRepository,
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
    PermissionDeniedError,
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
        user_repo = UserRepository(conn)
        actor = user_repo.get_by_id(user_id)
        if actor and actor.is_admin:
            raise PermissionDeniedError(
                "Access denied: Administrators cannot perform vehicle entry operations."
            )

        record_repo = ParkingRecordRepository(conn)
        slot_repo = SlotRepository(conn)
        floor_repo = FloorRepository(conn)
        audit_repo = AuditRepository(conn)

        # 1. Check if vehicle is already actively parked
        active_rec = record_repo.get_active_by_vehicle(clean_reg)
        if active_rec:
            raise DuplicateVehicleError(
                f"Vehicle '{clean_reg}' is already parked in slot '{active_rec.slot_id}' since {active_rec.entry_time}."
            )

        # 2. Check slot status and floor availability
        slot = slot_repo.get_by_id(slot_id)
        if not slot:
            raise SlotUnavailableError(f"Slot '{slot_id}' does not exist.")
        floor = floor_repo.get_by_id(slot.floor_id)
        if floor and not floor.is_active:
            raise SlotUnavailableError(f"Slot '{slot_id}' is on inactive floor '{floor.floor_name}'.")
        if not slot.is_enabled:
            raise SlotUnavailableError(f"Slot '{slot_id}' is currently disabled or under maintenance.")
        if slot.status != "Available":
            raise SlotUnavailableError(f"Slot '{slot_id}' is currently '{slot.status}' and cannot be assigned.")

        # 3. Snapshot the hourly rate strictly based on Vehicle Type
        hourly_rate_snapshot = self.pricing_service.get_vehicle_hourly_rate(clean_type)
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
        bill_data = self.pricing_service.calculate_vehicle_bill(
            hourly_rate=record.hourly_rate_applied,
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
        actor = UserRepository(conn).get_by_id(user_id)
        if actor and actor.is_admin:
            raise PermissionDeniedError(
                "Access denied: Administrators cannot perform vehicle exit operations."
            )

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
        bill = self.pricing_service.calculate_vehicle_bill(
            hourly_rate=record.hourly_rate_applied,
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

        # 4. Build complete receipt payload (structured data, thermal text, and printable HTML)
        updated_record = record_repo.get_by_id(record_id) or record
        receipt_data = self.build_receipt_payload(
            record=updated_record,
            exit_time=exit_time,
            duration_mins=duration_mins,
            bill=bill,
            receipt_number=receipt_number,
            cashier_name=username,
            payment_status=payment_status,
        )
        return receipt_data

    def get_receipt_for_record(self, record_id: int) -> Dict[str, Any]:
        """Reconstructs the complete receipt payload for a checked-out parking record."""
        conn = self._get_conn()
        record = ParkingRecordRepository(conn).get_by_id(record_id)
        if not record:
            raise ValidationError(f"Parking record #{record_id} not found.")
        if record.is_currently_parked or not record.exit_time:
            raise ValidationError("Vehicle has not exited yet. Receipt is generated upon checkout.")

        duration_mins = (
            record.total_duration_minutes
            if record.total_duration_minutes is not None
            else calculate_duration_minutes(record.entry_time, record.exit_time)
        )
        bill = self.pricing_service.calculate_vehicle_bill(
            hourly_rate=record.hourly_rate_applied,
            vehicle_type=record.vehicle_type,
            duration_minutes=duration_mins,
        )
        # Preserve persisted total_amount snapshot if billing rules changed later
        if record.total_amount is not None:
            bill["total_amount"] = float(record.total_amount)
        receipt_num = record.receipt_number or f"REC-{record.entry_time[:10].replace('-', '')}-{record.record_id:04d}"
        cashier = record.exit_by_username or record.entry_by_username or "Cashier"

        return self.build_receipt_payload(
            record=record,
            exit_time=record.exit_time,
            duration_mins=duration_mins,
            bill=bill,
            receipt_number=receipt_num,
            cashier_name=cashier,
            payment_status=record.payment_status or "Paid",
        )

    def build_receipt_payload(
        self,
        record: ParkingRecord,
        exit_time: str,
        duration_mins: int,
        bill: dict,
        receipt_number: str,
        cashier_name: str,
        payment_status: str = "Paid",
    ) -> Dict[str, Any]:
        """Constructs structured receipt data, monospaced text, and printable HTML."""
        receipt_text = self._generate_receipt_text(
            record=record,
            exit_time=exit_time,
            duration_mins=duration_mins,
            bill=bill,
            receipt_number=receipt_number,
            cashier_name=cashier_name,
        )
        payload = {
            "success": True,
            "record_id": record.record_id,
            "receipt_number": receipt_number,
            "vehicle_number": record.vehicle_number,
            "vehicle_type": record.vehicle_type,
            "floor_name": record.floor_name or "Building Parking",
            "slot_id": record.slot_id,
            "customer_name": record.customer_name or "Walk-in Customer",
            "customer_phone": record.customer_phone or "",
            "entry_time": record.entry_time,
            "exit_time": exit_time,
            "duration_minutes": duration_mins,
            "duration_formatted": format_duration(duration_mins),
            "hourly_rate": float(record.hourly_rate_applied),
            "chargeable_hours": int(bill["chargeable_hours"]),
            "subtotal": float(bill["subtotal"]),
            "is_grace_period": bool(bill["is_grace_period"]),
            "billing_note": bill.get("billing_note", ""),
            "total_amount": float(bill["total_amount"]),
            "payment_status": payment_status,
            "cashier_name": cashier_name,
            "currency_symbol": CURRENCY_SYMBOL,
            "receipt_text": receipt_text,
        }
        payload["receipt_html"] = self.generate_receipt_html(payload)
        return payload

    @staticmethod
    def _barcode_svg(code: str) -> str:
        """Generates a crisp deterministic SVG barcode strip for the receipt."""
        bars = []
        x = 0
        for idx, ch in enumerate(code):
            val = ord(ch)
            for bit in range(4):
                w = 3 if ((val >> bit) & 1) or (idx % 3 == 0 and bit == 0) else 1.5
                if bit % 2 == 0:
                    bars.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="38" fill="#0F172A"/>')
                x += w + 1.8
        total_w = max(180.0, x)
        return (
            f'<svg viewBox="0 0 {total_w:.0f} 38" width="220" height="38" '
            f'style="display:block;margin:0 auto;" aria-label="Receipt Barcode">{"".join(bars)}</svg>'
        )

    def generate_receipt_html(self, receipt: Dict[str, Any], auto_print: bool = False) -> str:
        """Generates a standalone printable official parking receipt HTML document."""
        esc = html.escape
        sym = esc(str(receipt.get("currency_symbol", CURRENCY_SYMBOL)))
        status_upper = esc(str(receipt.get("payment_status", "PAID")).upper())
        status_bg = "#D1FAE5" if status_upper == "PAID" else "#FEF3C7"
        status_fg = "#065F46" if status_upper == "PAID" else "#92400E"
        grace_row = (
            '<div class="row"><span>Grace Period</span><span class="badge-grace">APPLIED (FREE)</span></div>'
            if receipt.get("is_grace_period")
            else ""
        )
        cust_row = (
            f'<div class="row"><span>Customer</span><span>{esc(str(receipt["customer_name"]))}</span></div>'
            if receipt.get("customer_name") and receipt["customer_name"] != "Walk-in Customer"
            else ""
        )
        barcode_svg = self._barcode_svg(str(receipt.get("receipt_number", "PARKSMART")))
        auto_print_js = "<script>window.addEventListener('load', function(){ setTimeout(function(){ window.print(); }, 250); });</script>" if auto_print else ""

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Parking Receipt - {esc(str(receipt['receipt_number']))}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px 12px;
      background: #E2E8F0;
      font-family: "Segoe UI", Arial, sans-serif;
      color: #0F172A;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 14px;
    }}
    .actions-bar {{
      display: flex;
      gap: 10px;
    }}
    .act-btn {{
      border: none;
      border-radius: 8px;
      padding: 10px 18px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      color: #FFFFFF;
      background: #2563EB;
    }}
    .act-btn.sec {{ background: #059669; }}
    .ticket {{
      width: 360px;
      max-width: 100%;
      background: #FFFFFF;
      border: 1px solid #CBD5E1;
      border-radius: 10px;
      padding: 22px 20px;
      box-shadow: 0 10px 28px rgba(15, 23, 42, 0.16);
    }}
    .header {{ text-align: center; border-bottom: 2px dashed #CBD5E1; padding-bottom: 14px; margin-bottom: 14px; }}
    .logo {{
      width: 42px; height: 42px; border-radius: 10px; background: #1E3A8A; color: #FFFFFF;
      display: inline-flex; align-items: center; justify-content: center;
      font-weight: 800; font-size: 22px; margin-bottom: 6px;
    }}
    .brand {{ font-size: 18px; font-weight: 800; letter-spacing: 0.05em; }}
    .sub {{ font-size: 11px; color: #475569; margin-top: 2px; }}
    .title-pill {{
      display: inline-block; margin-top: 8px; padding: 3px 10px; border-radius: 999px;
      background: #EFF6FF; color: #1E40AF; font-size: 11px; font-weight: 700; letter-spacing: 0.04em;
    }}
    .section {{ border-bottom: 1.5px dashed #CBD5E1; padding-bottom: 10px; margin-bottom: 10px; }}
    .row {{
      display: flex; justify-content: space-between; align-items: baseline; gap: 10px;
      font-size: 13px; padding: 3px 0;
    }}
    .row span:first-child {{ color: #475569; }}
    .row span:last-child {{ font-weight: 600; text-align: right; }}
    .plate {{ font-family: "Consolas", monospace; font-size: 15px; font-weight: 800 !important; letter-spacing: 0.04em; }}
    .total-box {{
      background: #F8FAFC; border: 1.5px solid #0F172A; border-radius: 8px;
      padding: 12px 14px; margin: 12px 0;
      display: flex; justify-content: space-between; align-items: center;
    }}
    .total-label {{ font-size: 13px; font-weight: 800; letter-spacing: 0.04em; }}
    .total-val {{ font-size: 24px; font-weight: 900; color: #0F172A; }}
    .stamp {{
      display: inline-block; padding: 2px 10px; border-radius: 4px;
      background: {status_bg}; color: {status_fg}; font-size: 11px; font-weight: 800;
    }}
    .badge-grace {{ background: #DBEAFE; color: #1E40AF; padding: 1px 6px; border-radius: 4px; font-size: 11px; }}
    .barcode-wrap {{ text-align: center; margin-top: 14px; padding-top: 12px; border-top: 1.5px dashed #CBD5E1; }}
    .barcode-code {{ font-family: "Consolas", monospace; font-size: 11px; color: #475569; margin-top: 4px; }}
    .footer {{ text-align: center; font-size: 11px; color: #475569; margin-top: 12px; line-height: 1.5; }}
    @media print {{
      body {{ background: #FFFFFF; padding: 0; }}
      .actions-bar {{ display: none !important; }}
      .ticket {{ box-shadow: none; border: none; width: 100%; max-width: 80mm; margin: 0 auto; }}
    }}
  </style>
</head>
<body>
  <div class="actions-bar">
    <button class="act-btn" onclick="window.print()">Print / Save as PDF</button>
  </div>
  <div class="ticket">
    <div class="header">
      <div class="logo">P</div>
      <div class="brand">PARKSMART</div>
      <div class="sub">Smart Multi-Floor Parking Management</div>
      <div class="title-pill">OFFICIAL PARKING RECEIPT</div>
    </div>

    <div class="section">
      <div class="row"><span>Receipt No</span><span style="font-family:Consolas,monospace;">{esc(str(receipt['receipt_number']))}</span></div>
      <div class="row"><span>Issued At</span><span>{esc(str(receipt['exit_time']))}</span></div>
      <div class="row"><span>Cashier</span><span>{esc(str(receipt['cashier_name']))}</span></div>
      <div class="row"><span>Payment Status</span><span class="stamp">{status_upper}</span></div>
    </div>

    <div class="section">
      <div class="row"><span>Vehicle No</span><span class="plate">{esc(str(receipt['vehicle_number']))}</span></div>
      <div class="row"><span>Vehicle Type</span><span>{esc(str(receipt['vehicle_type']))}</span></div>
      <div class="row"><span>Building Floor</span><span>{esc(str(receipt['floor_name']))}</span></div>
      <div class="row"><span>Parking Slot</span><span>{esc(str(receipt['slot_id']))}</span></div>
      {cust_row}
    </div>

    <div class="section">
      <div class="row"><span>Check-In</span><span>{esc(str(receipt['entry_time']))}</span></div>
      <div class="row"><span>Check-Out</span><span>{esc(str(receipt['exit_time']))}</span></div>
      <div class="row"><span>Duration</span><span>{esc(str(receipt['duration_formatted']))} ({esc(str(receipt['duration_minutes']))} mins)</span></div>
    </div>

    <div class="section" style="border-bottom:none;padding-bottom:0;margin-bottom:0;">
      <div class="row"><span>{esc(str(receipt['vehicle_type']))} Rate</span><span>{sym}{float(receipt['hourly_rate']):.2f}/hr</span></div>
      <div class="row"><span>Hours Billed</span><span>{esc(str(receipt['chargeable_hours']))} hr(s)</span></div>
      <div class="row"><span>Subtotal</span><span>{sym}{float(receipt['subtotal']):.2f}</span></div>
      {grace_row}
    </div>

    <div class="total-box">
      <span class="total-label">TOTAL {status_upper}</span>
      <span class="total-val">{sym}{float(receipt['total_amount']):.2f}</span>
    </div>

    <div class="barcode-wrap">
      {barcode_svg}
      <div class="barcode-code">{esc(str(receipt['receipt_number']))}</div>
    </div>

    <div class="footer">
      <strong>Thank you for parking with ParkSmart!</strong><br/>
      Drive Safely &bull; Please retain receipt for verification
    </div>
  </div>
  {auto_print_js}
</body>
</html>"""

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
            f"Floor       : {record.floor_name or 'Building Parking'}",
            f"Slot Number : {record.slot_id}",
            f"Entry Time  : {record.entry_time}",
            f"Exit Time   : {exit_time}",
            f"Duration    : {format_duration(duration_mins)} ({duration_mins} mins)",
            divider,
            f"Vehicle Rate: {CURRENCY_SYMBOL}{record.hourly_rate_applied:.2f}/hr",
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
        floors = FloorRepository(conn).list_with_stats()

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
            "recent_records": recent_records,
            "floors": floors,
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

