"""
ParkSmart — Vehicle Entry Registration View
===========================================
Form to register incoming vehicles, assign available parking slots,
normalize license plates, and preview applicable pricing rates.
"""

import customtkinter as ctk
from config.settings import VEHICLE_TYPES, CURRENCY_SYMBOL
from config.theme import FONTS
from services.parking_service import ParkingService
from services.auth_service import AuthService
from database.connection import get_connection
from database.repositories import SlotRepository
from utils.exceptions import ValidationError, DuplicateVehicleError, SlotUnavailableError, ParkSmartError
from ui.components.toast import Toast


class VehicleEntryView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, on_entry_completed=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.on_entry_completed = on_entry_completed
        self.conn = get_connection()
        self.parking_service = ParkingService(self.conn)
        self.slot_repo = SlotRepository(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Centered form card
        self.card = ctk.CTkFrame(self, width=580, corner_radius=16)
        self.card.grid(row=0, column=0, padx=20, pady=20)
        self.card.grid_columnconfigure(0, weight=1)

        self._build_form()
        self.refresh()

    def _build_form(self):
        # Header
        header_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        header_frame.pack(fill="x", padx=36, pady=(28, 16))

        ctk.CTkLabel(header_frame, text="🚗  New Vehicle Entry", font=FONTS["title"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(
            header_frame,
            text="Assign a slot and record vehicle entry timestamp.",
            font=FONTS["caption"],
            text_color=("gray60", "gray70"),
            anchor="w"
        ).pack(anchor="w")

        # Form content frame
        self.form = ctk.CTkFrame(self.card, fg_color="transparent")
        self.form.pack(fill="x", padx=36, pady=(0, 20))
        self.form.grid_columnconfigure(0, weight=1)
        self.form.grid_columnconfigure(1, weight=1)

        # Row 0: Vehicle Registration Number
        ctk.CTkLabel(self.form, text="Vehicle Registration No. *", font=FONTS["body_bold"], anchor="w").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(4, 2)
        )
        self.reg_entry = ctk.CTkEntry(
            self.form, height=40, font=FONTS["body"],
            placeholder_text="e.g. MH12AB1234 or DL 01 CD 5678"
        )
        self.reg_entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        # Row 1: Vehicle Type & Parking Slot (side-by-side)
        ctk.CTkLabel(self.form, text="Vehicle Type *", font=FONTS["body_bold"], anchor="w").grid(
            row=2, column=0, sticky="w", pady=(4, 2)
        )
        self.type_combo = ctk.CTkComboBox(
            self.form,
            values=list(VEHICLE_TYPES.keys()),
            height=40,
            command=lambda v: self._update_pricing_preview()
        )
        self.type_combo.set("Car")
        self.type_combo.grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=(0, 12))

        ctk.CTkLabel(self.form, text="Assign Parking Slot *", font=FONTS["body_bold"], anchor="w").grid(
            row=2, column=1, sticky="w", pady=(4, 2)
        )
        self.slot_combo = ctk.CTkComboBox(
            self.form,
            values=["Loading slots..."],
            height=40,
            command=lambda v: self._update_pricing_preview()
        )
        self.slot_combo.grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=(0, 12))

        # Row 2: Customer Name (Optional) & Customer Phone (Optional)
        ctk.CTkLabel(self.form, text="Customer Name (Optional)", font=FONTS["body_bold"], anchor="w").grid(
            row=4, column=0, sticky="w", pady=(4, 2)
        )
        self.cust_name_entry = ctk.CTkEntry(
            self.form, height=40, font=FONTS["body"],
            placeholder_text="e.g. John Doe"
        )
        self.cust_name_entry.grid(row=5, column=0, sticky="ew", padx=(0, 8), pady=(0, 14))

        ctk.CTkLabel(self.form, text="Phone Number (Optional)", font=FONTS["body_bold"], anchor="w").grid(
            row=4, column=1, sticky="w", pady=(4, 2)
        )
        self.cust_phone_entry = ctk.CTkEntry(
            self.form, height=40, font=FONTS["body"],
            placeholder_text="e.g. 9876543210"
        )
        self.cust_phone_entry.grid(row=5, column=1, sticky="ew", padx=(8, 0), pady=(0, 14))

        # Fee Preview Box
        self.preview_box = ctk.CTkFrame(self.card, corner_radius=8, fg_color=("#E5E7EB", "#1F2937"))
        self.preview_box.pack(fill="x", padx=36, pady=(0, 14))

        self.preview_label = ctk.CTkLabel(
            self.preview_box,
            text="Calculating applicable parking fee...",
            font=FONTS["caption"],
            anchor="w"
        )
        self.preview_label.pack(padx=14, pady=8, anchor="w")

        # Feedback Error Label
        self.error_label = ctk.CTkLabel(self.card, text="", font=FONTS["caption"], text_color="#EF4444", wraplength=480)
        self.error_label.pack(padx=36, pady=(0, 8))

        # Submit Button
        self.submit_btn = ctk.CTkButton(
            self.card,
            text="Confirm & Register Vehicle Entry",
            height=44,
            font=FONTS["body_bold"],
            fg_color="#10B981",
            hover_color="#059669",
            command=self._handle_submit
        )
        self.submit_btn.pack(fill="x", padx=36, pady=(0, 28))

    def refresh(self):
        """Reloads available parking slots from database."""
        available_slots = self.slot_repo.list_available()
        self.slot_mapping = {}

        if available_slots:
            options = []
            for s in available_slots:
                label = f"{s.slot_id} • {s.category} ({CURRENCY_SYMBOL}{s.base_hourly_rate:.2f}/hr)"
                options.append(label)
                self.slot_mapping[label] = s
            self.slot_combo.configure(values=options)
            self.slot_combo.set(options[0])
            self.submit_btn.configure(state="normal")
        else:
            self.slot_combo.configure(values=["No Available Slots"])
            self.slot_combo.set("No Available Slots")
            self.submit_btn.configure(state="disabled")

        self._update_pricing_preview()

    def _update_pricing_preview(self):
        selected_slot_label = self.slot_combo.get()
        selected_slot = self.slot_mapping.get(selected_slot_label)
        vtype = self.type_combo.get()

        if not selected_slot:
            self.preview_label.configure(text="No slot selected. All slots may be occupied or disabled.")
            return

        mult = VEHICLE_TYPES.get(vtype, 1.0)
        eff_rate = selected_slot.base_hourly_rate * mult
        self.preview_label.configure(
            text=f"Selected: {selected_slot.slot_id} [{selected_slot.category}]   |   "
                 f"Base: {CURRENCY_SYMBOL}{selected_slot.base_hourly_rate:.2f}/hr   |   "
                 f"Multiplier ({vtype}): {mult:.1f}x   |   "
                 f"Effective Rate: {CURRENCY_SYMBOL}{eff_rate:.2f}/hr"
        )

    def _handle_submit(self):
        self.error_label.configure(text="")
        reg_no = self.reg_entry.get().strip()
        vtype = self.type_combo.get()
        slot_label = self.slot_combo.get()
        slot = self.slot_mapping.get(slot_label)
        cust_name = self.cust_name_entry.get().strip()
        cust_phone = self.cust_phone_entry.get().strip()

        if not slot:
            self.error_label.configure(text="Please select an available parking slot.")
            return

        user = self.auth_service.session.current_user
        user_id = user.user_id if user else 1
        username = user.username if user else "Attendant"

        try:
            record = self.parking_service.register_entry(
                vehicle_number=reg_no,
                vehicle_type=vtype,
                slot_id=slot.slot_id,
                user_id=user_id,
                username=username,
                customer_name=cust_name,
                customer_phone=cust_phone
            )
            # Reset Form
            self.reg_entry.delete(0, "end")
            self.cust_name_entry.delete(0, "end")
            self.cust_phone_entry.delete(0, "end")
            self.refresh()

            Toast(
                self,
                f"Vehicle '{record.vehicle_number}' parked in Slot '{record.slot_id}' successfully!",
                level="success"
            ).pack(pady=4)

            if self.on_entry_completed:
                self.on_entry_completed(record)

        except (ValidationError, DuplicateVehicleError, SlotUnavailableError, ParkSmartError) as e:
            self.error_label.configure(text=str(e))
        except Exception as e:
            self.error_label.configure(text=f"Registration failed: {str(e)}")

