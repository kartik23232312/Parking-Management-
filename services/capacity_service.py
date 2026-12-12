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

from typing import Dict, Any, List, Optional
from database.connection import get_connection
from database.repositories import SlotRepository, FloorRepository, SettingsRepository, AuditRepository, ParkingRecordRepository
from utils.validators import validate_capacity, validate_parking_fee, validate_slot_category
from utils.exceptions import CapacityError, ValidationError, PermissionDeniedError, SlotUnavailableError
from utils.logger import log_info, log_warning, log_error
from utils.helpers import now_iso
from config.settings import SLOT_ID_PREFIX, DEFAULT_HOURLY_RATE, DEFAULT_SLOT_CATEGORY, SLOT_CATEGORIES, MAX_CAPACITY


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
            floor_repo = FloorRepository(conn)
            active_floors = floor_repo.list_all(active_only=True)
            target_floor_id = active_floors[-1].floor_id if active_floors else 1

            for i in range(1, num_to_add + 1):
                next_number = max_number + i
                slot_id = f"{SLOT_ID_PREFIX}{next_number:03d}"
                category = DEFAULT_SLOT_CATEGORY
                rate = DEFAULT_HOURLY_RATE

                # Check if this slot ID previously existed and was disabled
                cur.execute("SELECT slot_id FROM parking_slots WHERE slot_id = ?;", (slot_id,))
                existing = cur.fetchone()
                if existing:
                    cur.execute(
                        """UPDATE parking_slots 
                           SET is_enabled = 1, status = 'Available', base_hourly_rate = ?, floor_id = ?, updated_at = ?
                           WHERE slot_id = ?;""",
                        (rate, target_floor_id, now_iso(), slot_id)
                    )
                else:
                    slot_repo.add_slot(slot_id, next_number, category, rate, floor_id=target_floor_id)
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

    # =========================================================================
    # MULTI-FLOOR BUILDING MANAGEMENT (ADMIN ONLY)
    # =========================================================================
    def list_floors_with_stats(self) -> List[Dict[str, Any]]:
        """Returns all building floors along with per-floor slot counts."""
        return FloorRepository(self._get_conn()).list_with_stats()

    def add_floor(
        self,
        floor_code: str,
        floor_name: str,
        floor_number: int,
        initial_slots: int = 0,
        category: str = DEFAULT_SLOT_CATEGORY,
        hourly_rate: Optional[float] = None,
        description: Optional[str] = None,
        admin_user_id: int = 1,
        username: str = "Admin",
    ) -> Dict[str, Any]:
        """Creates a new building parking floor and optionally provisions initial slots on it."""
        clean_code = (floor_code or "").strip().upper()
        clean_name = (floor_name or "").strip()
        if not clean_code or len(clean_code) > 10:
            raise ValidationError("Floor code must be 1 to 10 characters (e.g. L2, B1).", field="floor_code")
        if not clean_name or len(clean_name) < 2:
            raise ValidationError("Floor name must be at least 2 characters.", field="floor_name")

        try:
            fnum = int(floor_number)
        except (TypeError, ValueError):
            raise ValidationError("Floor level number must be an integer.", field="floor_number")

        try:
            init_count = int(initial_slots or 0)
        except (TypeError, ValueError):
            raise ValidationError("Initial slots count must be a valid integer.", field="initial_slots")
        if init_count < 0 or init_count > 100:
            raise ValidationError("Initial slots per floor must be between 0 and 100.", field="initial_slots")

        valid_cat = DEFAULT_SLOT_CATEGORY
        rate_to_use = DEFAULT_HOURLY_RATE

        conn = self._get_conn()
        floor_repo = FloorRepository(conn)
        slot_repo = SlotRepository(conn)
        settings_repo = SettingsRepository(conn)
        audit_repo = AuditRepository(conn)
        cur = conn.cursor()

        cur.execute(
            "SELECT floor_id FROM floors WHERE UPPER(floor_code) = ? OR LOWER(floor_name) = LOWER(?) OR floor_number = ?;",
            (clean_code, clean_name, fnum),
        )
        if cur.fetchone():
            raise ValidationError(
                f"A floor with code '{clean_code}', name '{clean_name}', or level '{fnum}' already exists."
            )

        current_cap = self.get_current_capacity()
        if current_cap + init_count > MAX_CAPACITY:
            raise CapacityError(
                f"Adding {init_count} slots exceeds maximum building capacity ({MAX_CAPACITY})."
            )

        floor_id = floor_repo.create(
            floor_code=clean_code,
            floor_name=clean_name,
            floor_number=fnum,
            description=description.strip() if description and description.strip() else None,
        )

        added_slots = []
        if init_count > 0:
            max_number = slot_repo.get_max_slot_number()
            for i in range(1, init_count + 1):
                next_num = max_number + i
                slot_id = f"{SLOT_ID_PREFIX}{next_num:03d}"
                slot_repo.add_slot(slot_id, next_num, valid_cat, rate_to_use, floor_id=floor_id)
                added_slots.append(slot_id)
            settings_repo.set("capacity", str(current_cap + init_count), "Configured parking capacity")

        audit_repo.log(
            action="FLOOR_ADDED",
            module="capacity_service",
            details=f"Floor '{clean_name}' [{clean_code}] (level {fnum}) added with {init_count} slots by {username}.",
            user_id=admin_user_id,
            username=username,
        )
        conn.commit()
        log_info("capacity_service", "add_floor", f"Floor {clean_name} created with {init_count} slots.")
        return {
            "success": True,
            "floor": floor_repo.get_by_id(floor_id),
            "added_slot_ids": added_slots,
            "message": f"Floor '{clean_name}' created with {init_count} new parking slot(s).",
        }

    def add_slots_to_floor(
        self,
        floor_id: int,
        count: int,
        category: str = DEFAULT_SLOT_CATEGORY,
        hourly_rate: Optional[float] = None,
        admin_user_id: int = 1,
        username: str = "Admin",
    ) -> Dict[str, Any]:
        """Adds new sequential parking slots to an existing active building floor."""
        try:
            num_to_add = int(count)
        except (TypeError, ValueError):
            raise ValidationError("Number of slots to add must be an integer.", field="count")
        if num_to_add < 1 or num_to_add > 100:
            raise ValidationError("You can add between 1 and 100 slots at a time.", field="count")

        valid_cat = DEFAULT_SLOT_CATEGORY
        rate_to_use = DEFAULT_HOURLY_RATE

        conn = self._get_conn()
        floor_repo = FloorRepository(conn)
        slot_repo = SlotRepository(conn)
        settings_repo = SettingsRepository(conn)
        audit_repo = AuditRepository(conn)

        floor = floor_repo.get_by_id(int(floor_id))
        if not floor:
            raise ValidationError("Selected building floor does not exist.")
        if not floor.is_active:
            raise CapacityError(f"Floor '{floor.floor_name}' is inactive. Activate it before adding slots.")

        current_cap = self.get_current_capacity()
        if current_cap + num_to_add > MAX_CAPACITY:
            raise CapacityError(f"Cannot exceed maximum capacity ({MAX_CAPACITY} slots).")

        max_number = slot_repo.get_max_slot_number()
        added_slots = []
        for i in range(1, num_to_add + 1):
            next_num = max_number + i
            slot_id = f"{SLOT_ID_PREFIX}{next_num:03d}"
            slot_repo.add_slot(slot_id, next_num, valid_cat, rate_to_use, floor_id=floor.floor_id)
            added_slots.append(slot_id)

        new_cap = current_cap + num_to_add
        settings_repo.set("capacity", str(new_cap), "Configured parking capacity")
        audit_repo.log(
            action="SLOTS_ADDED_TO_FLOOR",
            module="capacity_service",
            details=f"Added {num_to_add} {valid_cat} slots ({', '.join(added_slots)}) to '{floor.floor_name}' by {username}.",
            user_id=admin_user_id,
            username=username,
        )
        conn.commit()
        return {
            "success": True,
            "floor_name": floor.floor_name,
            "added_slot_ids": added_slots,
            "new_capacity": new_cap,
            "message": f"Added {num_to_add} slot(s) to {floor.floor_name} (Total: {new_cap}).",
        }

    def update_floor(
        self,
        floor_id: int,
        floor_name: str,
        description: Optional[str],
        is_active: bool,
        admin_user_id: int = 1,
        username: str = "Admin",
    ) -> Dict[str, Any]:
        """Updates floor metadata or active state safely (blocks disabling floors with parked vehicles)."""
        clean_name = (floor_name or "").strip()
        if not clean_name or len(clean_name) < 2:
            raise ValidationError("Floor name must be at least 2 characters.", field="floor_name")

        conn = self._get_conn()
        floor_repo = FloorRepository(conn)
        audit_repo = AuditRepository(conn)
        cur = conn.cursor()

        floor = floor_repo.get_by_id(int(floor_id))
        if not floor:
            raise ValidationError("Floor not found.")

        if not is_active:
            cur.execute(
                """SELECT COUNT(*) FROM parking_slots
                   WHERE floor_id = ? AND is_enabled = 1 AND status = 'Occupied';""",
                (floor.floor_id,),
            )
            if cur.fetchone()[0] > 0:
                raise CapacityError(
                    f"Cannot deactivate '{floor.floor_name}' while vehicles are actively parked on it."
                )

        floor_repo.update(
            floor_id=floor.floor_id,
            floor_name=clean_name,
            description=description.strip() if description and description.strip() else None,
            is_active=bool(is_active),
        )
        audit_repo.log(
            action="FLOOR_UPDATED",
            module="capacity_service",
            details=f"Floor '{clean_name}' updated (active={bool(is_active)}) by {username}.",
            user_id=admin_user_id,
            username=username,
        )
        conn.commit()
        return {"success": True, "message": f"Floor '{clean_name}' updated."}

    def update_slot_status(
        self,
        slot_id: str,
        new_status: str,
        admin_user_id: int = 1,
        username: str = "Admin",
    ) -> Dict[str, Any]:
        """Allows Admin to mark an unoccupied slot as Available, Reserved, or Maintenance."""
        allowed = ("Available", "Reserved", "Maintenance")
        if new_status not in allowed:
            raise ValidationError(f"Admin can set status to: {', '.join(allowed)}.", field="status")

        conn = self._get_conn()
        slot_repo = SlotRepository(conn)
        audit_repo = AuditRepository(conn)

        slot = slot_repo.get_by_id(slot_id)
        if not slot:
            raise SlotUnavailableError(f"Slot '{slot_id}' does not exist.")
        if slot.status == "Occupied":
            raise CapacityError(f"Cannot change status of occupied slot '{slot_id}'. Process vehicle exit first.")

        slot_repo.update_status(slot_id, new_status)
        audit_repo.log(
            action="SLOT_STATUS_UPDATED",
            module="capacity_service",
            details=f"Slot {slot_id} status changed from '{slot.status}' to '{new_status}' by {username}.",
            user_id=admin_user_id,
            username=username,
        )
        conn.commit()
        return {"success": True, "message": f"Slot {slot_id} marked as {new_status}."}

