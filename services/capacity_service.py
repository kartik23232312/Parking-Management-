"""
ParkSmart — Dynamic Parking Capacity Service
===========================================
Allows administrators to safely expand or reduce the total parking capacity.
Enforces strict TQM Q09 safety rules:
1. Never deletes occupied slots or slots with parked vehicles.
2. Preserves historical records and foreign key integrity.
3. Automatically generates sequential slot IDs (e.g. P021, P022).
4. Executes all modifications within an atomic database transaction.
"""

from typing import Dict, Any, List
from database.connection import get_connection
from database.repositories import SlotRepository, SettingsRepository, AuditRepository, ParkingRecordRepository
from utils.validators import validate_capacity
from utils.exceptions import CapacityError, ValidationError, PermissionDeniedError
from utils.logger import log_info, log_warning, log_error
from utils.helpers import now_iso
from config.settings import SLOT_ID_PREFIX, DEFAULT_HOURLY_RATE, SLOT_CATEGORIES


class CapacityService:
    def __init__(self, conn=None):
        self._conn = conn

    def _get_conn(self):
        if self._conn:
            return self._conn
        return get_connection()

    def get_current_capacity(self) -> int:
        """Returns the total number of enabled parking slots."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM parking_slots WHERE is_enabled = 1;")
        return cur.fetchone()[0]

    def update_capacity(self, new_capacity: int, admin_user_id: int, username: str) -> Dict[str, Any]:
        """
        Dynamically adjusts total parking capacity.
        Expands or safely contracts parking slots.
        """
        target_capacity = validate_capacity(new_capacity)
        conn = self._get_conn()
        slot_repo = SlotRepository(conn)
        settings_repo = SettingsRepository(conn)
        audit_repo = AuditRepository(conn)
        cur = conn.cursor()

        # Fetch all currently active/enabled slots ordered by slot_number
        cur.execute(
            """SELECT slot_id, slot_number, status, is_enabled 
               FROM parking_slots 
               WHERE is_enabled = 1 
               ORDER BY slot_number ASC;"""
        )
        current_slots = cur.fetchall()
        current_count = len(current_slots)

        if target_capacity == current_count:
            return {
                "success": True,
                "message": f"Capacity is already set to {target_capacity} slots.",
                "old_capacity": current_count,
                "new_capacity": target_capacity,
                "slots_added": 0,
                "slots_removed": 0
            }

        # ---------------------------------------------------------------------
        # CASE A: EXPAND CAPACITY
        # ---------------------------------------------------------------------
        if target_capacity > current_count:
            num_to_add = target_capacity - current_count
            max_number = slot_repo.get_max_slot_number()
            added_slots = []

            for i in range(1, num_to_add + 1):
                next_number = max_number + i
                slot_id = f"{SLOT_ID_PREFIX}{next_number:03d}"
                category = "Standard"
                rate = SLOT_CATEGORIES.get("Standard", DEFAULT_HOURLY_RATE)

                # Check if this slot ID previously existed and was disabled
                cur.execute("SELECT slot_id FROM parking_slots WHERE slot_id = ?;", (slot_id,))
                existing = cur.fetchone()
                if existing:
                    cur.execute(
                        """UPDATE parking_slots 
                           SET is_enabled = 1, status = 'Available', base_hourly_rate = ?, updated_at = ?
                           WHERE slot_id = ?;""",
                        (rate, now_iso(), slot_id)
                    )
                else:
                    slot_repo.add_slot(slot_id, next_number, category, rate)
                added_slots.append(slot_id)

            settings_repo.set("capacity", str(target_capacity), "Configured parking capacity")
            audit_repo.log(
                action="CAPACITY_INCREASED",
                module="capacity_service",
                details=f"Capacity expanded from {current_count} to {target_capacity}. Created slots: {', '.join(added_slots)}.",
                user_id=admin_user_id,
                username=username
            )
            conn.commit()
            log_info("capacity_service", "update_capacity", f"Expanded capacity to {target_capacity}")
            return {
                "success": True,
                "message": f"Successfully expanded capacity by {num_to_add} slots (Total: {target_capacity}).",
                "old_capacity": current_count,
                "new_capacity": target_capacity,
                "slots_added": num_to_add,
                "slots_removed": 0,
                "added_slot_ids": added_slots
            }

        # ---------------------------------------------------------------------
        # CASE B: REDUCE CAPACITY SAFELY
        # ---------------------------------------------------------------------
        num_to_remove = current_count - target_capacity
        # Slots to remove are chosen from highest slot numbers downwards
        candidate_slots = current_slots[-num_to_remove:]

        # Safety Check 1: Are ANY of the candidate slots currently occupied or reserved?
        for slot in candidate_slots:
            if slot["status"] != "Available":
                raise CapacityError(
                    f"Cannot reduce capacity to {target_capacity}: Slot '{slot['slot_id']}' is currently '{slot['status']}'. "
                    f"Free or relocate all vehicles before reducing capacity."
                )

        # Safety Check 2: Are there active parking records attached to these slots?
        for slot in candidate_slots:
            cur.execute(
                "SELECT COUNT(*) FROM parking_records WHERE slot_id = ? AND is_active = 1 AND exit_time IS NULL;",
                (slot["slot_id"],)
            )
            if cur.fetchone()[0] > 0:
                raise CapacityError(
                    f"Cannot reduce capacity: Slot '{slot['slot_id']}' has an active vehicle parked."
                )

        # Safe removal / retirement
        removed_ids = []
        for slot in candidate_slots:
            slot_id = slot["slot_id"]
            # Check if historical parking records reference this slot
            cur.execute("SELECT COUNT(*) FROM parking_records WHERE slot_id = ?;", (slot_id,))
            has_history = cur.fetchone()[0] > 0

            if has_history:
                # Disable the slot to preserve foreign key references and financial history
                cur.execute(
                    """UPDATE parking_slots SET is_enabled = 0, status = 'Maintenance', updated_at = ?
                       WHERE slot_id = ?;""",
                    (now_iso(), slot_id)
                )
            else:
                # No records reference this slot: safe to delete
                slot_repo.delete_slot(slot_id)

            removed_ids.append(slot_id)

        settings_repo.set("capacity", str(target_capacity), "Configured parking capacity")
        audit_repo.log(
            action="CAPACITY_REDUCED",
            module="capacity_service",
            details=f"Capacity reduced from {current_count} to {target_capacity}. Decommissioned slots: {', '.join(removed_ids)}.",
            user_id=admin_user_id,
            username=username
        )
        conn.commit()
        log_info("capacity_service", "update_capacity", f"Reduced capacity to {target_capacity}")
        return {
            "success": True,
            "message": f"Successfully reduced capacity by {num_to_remove} slots (Total: {target_capacity}).",
            "old_capacity": current_count,
            "new_capacity": target_capacity,
            "slots_added": 0,
            "slots_removed": num_to_remove,
            "removed_slot_ids": removed_ids
        }

