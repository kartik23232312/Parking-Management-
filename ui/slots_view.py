"""
ParkSmart — Parking Slots & Dynamic Capacity Management View
============================================================
Visual grid of all parking slots with real-time status badges, category filters,
individual slot price editor modal, and safe dynamic capacity adjustment dialog.
"""

import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from config.settings import CURRENCY_SYMBOL, SLOT_CATEGORIES
from config.theme import THEMES, FONTS, SLOT_COLORS
from services.capacity_service import CapacityService
from services.pricing_service import PricingService
from services.auth_service import AuthService
from database.repositories import SlotRepository
from database.connection import get_connection
from utils.exceptions import CapacityError, ValidationError, ParkSmartError
from ui.components.toast import Toast


class SlotsView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.conn = get_connection()
        self.slot_repo = SlotRepository(self.conn)
        self.capacity_service = CapacityService(self.conn)
        self.pricing_service = PricingService(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_top_controls()
        self._build_stats_summary()
        self._build_slots_grid_container()
        self.refresh()

    # =========================================================================
    # TOP TOOLBAR & FILTERS
    # =========================================================================
    def _build_top_controls(self):
        ctrl_frame = ctk.CTkFrame(self, fg_color="transparent")
        ctrl_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctrl_frame.grid_columnconfigure(0, weight=1)

        # Filters on left
        filters_left = ctk.CTkFrame(ctrl_frame, fg_color="transparent")
        filters_left.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(filters_left, text="Category:", font=FONTS["body_bold"]).pack(side="left", padx=(0, 6))
        self.category_filter = ctk.CTkComboBox(
            filters_left,
            values=["All", "Standard", "Premium", "VIP", "Disabled/EV"],
            width=130,
            command=lambda v: self.render_slots()
        )
        self.category_filter.set("All")
        self.category_filter.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(filters_left, text="Status:", font=FONTS["body_bold"]).pack(side="left", padx=(0, 6))
        self.status_filter = ctk.CTkComboBox(
            filters_left,
            values=["All", "Available", "Occupied", "Reserved", "Maintenance"],
            width=130,
            command=lambda v: self.render_slots()
        )
        self.status_filter.set("All")
        self.status_filter.pack(side="left")

        # Admin Actions on right
        if self.auth_service.session.is_admin:
            actions_right = ctk.CTkFrame(ctrl_frame, fg_color="transparent")
            actions_right.grid(row=0, column=1, sticky="e")

            cap_btn = ctk.CTkButton(
                actions_right,
                text="⚙ Adjust Capacity",
                font=FONTS["body_bold"],
                height=36,
                fg_color="#3B82F6",
                hover_color="#2563EB",
                command=self._open_capacity_dialog
            )
            cap_btn.pack(side="right", padx=(10, 0))

    # =========================================================================
    # SUMMARY STATS BAR
    # =========================================================================
    def _build_stats_summary(self):
        self.summary_frame = ctk.CTkFrame(self, height=44, corner_radius=10)
        self.summary_frame.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        
        self.summary_label = ctk.CTkLabel(
            self.summary_frame,
            text="Loading slot statistics...",
            font=FONTS["body_bold"],
            anchor="w"
        )
        self.summary_label.pack(side="left", padx=16, pady=8)

    # =========================================================================
    # SCROLLABLE GRID CONTAINER
    # =========================================================================
    def _build_slots_grid_container(self):
        self.scroll_canvas = ctk.CTkScrollableFrame(self, corner_radius=12)
        self.scroll_canvas.grid(row=2, column=0, sticky="nsew")
        for i in range(5):
            self.scroll_canvas.grid_columnconfigure(i, weight=1)

    def refresh(self):
        """Refreshes slots from database and updates display."""
        self.slots = self.slot_repo.list_all()
        counts = self.slot_repo.count_by_status()
        total_enabled = sum(c for k, c in counts.items() if k != "Disabled")

        self.summary_label.configure(
            text=f"Total Capacity: {total_enabled} slots   |   "
                 f"🟢 Available: {counts.get('Available', 0)}   |   "
                 f"🔴 Occupied: {counts.get('Occupied', 0)}   |   "
                 f"🟡 Reserved: {counts.get('Reserved', 0)}   |   "
                 f"⚪ Maintenance: {counts.get('Maintenance', 0) + counts.get('Disabled', 0)}"
        )
        self.render_slots()

    def render_slots(self):
        """Renders slot cards in a responsive multi-column grid."""
        for widget in self.scroll_canvas.winfo_children():
            widget.destroy()

        cat_filter = self.category_filter.get()
        status_filter = self.status_filter.get()
        mode = ctk.get_appearance_mode().lower()

        filtered = []
        for s in self.slots:
            if cat_filter != "All" and s.category != cat_filter:
                continue
            if status_filter != "All" and s.status != status_filter:
                continue
            filtered.append(s)

        if not filtered:
            empty_lbl = ctk.CTkLabel(
                self.scroll_canvas,
                text="No parking slots match the selected filters.",
                font=FONTS["section"],
                text_color=("gray50", "gray70")
            )
            empty_lbl.grid(row=0, column=0, columnspan=5, pady=40)
            return

        cols = 5
        for idx, slot in enumerate(filtered):
            r = idx // cols
            c = idx % cols

            # Status color scheme
            style = SLOT_COLORS.get(slot.status, SLOT_COLORS["Available"])[mode]

            card = ctk.CTkFrame(
                self.scroll_canvas,
                corner_radius=10,
                border_width=1,
                border_color=style["border"],
                fg_color=style["bg"]
            )
            card.grid(row=r, column=c, padx=6, pady=6, sticky="ew")
            card.grid_columnconfigure(0, weight=1)

            # Slot ID
            id_lbl = ctk.CTkLabel(
                card,
                text=slot.slot_id,
                font=FONTS["slot_number"],
                text_color=style["text"]
            )
            id_lbl.pack(pady=(10, 2))

            # Category & Rate
            sub_lbl = ctk.CTkLabel(
                card,
                text=f"{slot.category}\n{CURRENCY_SYMBOL}{slot.base_hourly_rate:.2f}/hr",
                font=FONTS["caption"],
                text_color=style["text"]
            )
            sub_lbl.pack(pady=(0, 6))

            # Status Badge Button
            is_admin = self.auth_service.session.is_admin
            btn_text = f" {slot.status} "
            if is_admin:
                btn_text += " ✏️"

            status_btn = ctk.CTkButton(
                card,
                text=btn_text,
                font=FONTS["badge"],
                height=24,
                fg_color=style["badge"],
                hover_color=style["border"],
                text_color="#FFFFFF",
                command=lambda s=slot: self._on_slot_clicked(s)
            )
            status_btn.pack(pady=(0, 10), padx=8)

    def _on_slot_clicked(self, slot):
        if not self.auth_service.session.is_admin:
            return  # Attendants view-only
        self._open_pricing_dialog(slot)

    # =========================================================================
    # DIALOG: INDIVIDUAL SLOT PRICING & CATEGORY
    # =========================================================================
    def _open_pricing_dialog(self, slot):
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Configure Slot {slot.slot_id} Pricing")
        dialog.geometry("420x500")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(dialog, text=f"Edit Slot {slot.slot_id}", font=FONTS["title"]).pack(pady=(20, 6))
        ctk.CTkLabel(
            dialog,
            text=f"Current Rate: {CURRENCY_SYMBOL}{slot.base_hourly_rate:.2f}/hr ({slot.category})",
            font=FONTS["caption"],
            text_color=("gray60", "gray70")
        ).pack(pady=(0, 16))

        # Category
        ctk.CTkLabel(dialog, text="Category", font=FONTS["body_bold"], anchor="w").pack(padx=30, anchor="w")
        cat_combo = ctk.CTkComboBox(dialog, values=list(SLOT_CATEGORIES.keys()), width=320)
        cat_combo.set(slot.category)
        cat_combo.pack(pady=(4, 12))

        # Hourly Rate
        ctk.CTkLabel(dialog, text="Hourly Rate (₹)", font=FONTS["body_bold"], anchor="w").pack(padx=30, anchor="w")
        rate_entry = ctk.CTkEntry(dialog, width=320)
        rate_entry.insert(0, f"{slot.base_hourly_rate:.2f}")
        rate_entry.pack(pady=(4, 12))

        # Audit Reason
        ctk.CTkLabel(dialog, text="Reason for Change", font=FONTS["body_bold"], anchor="w").pack(padx=30, anchor="w")
        reason_entry = ctk.CTkEntry(dialog, width=320, placeholder_text="e.g. Rate revision for VIP zone")
        reason_entry.pack(pady=(4, 16))

        err_lbl = ctk.CTkLabel(dialog, text="", text_color="#EF4444", font=FONTS["caption"])
        err_lbl.pack(pady=(0, 8))

        def save_price():
            err_lbl.configure(text="")
            try:
                new_cat = cat_combo.get()
                new_rate = float(rate_entry.get().strip())
                reason = reason_entry.get().strip() or "Manual update by admin"
                user = self.auth_service.session.current_user

                self.pricing_service.update_slot_pricing(
                    slot_id=slot.slot_id,
                    new_rate=new_rate,
                    category=new_cat,
                    changed_by_user_id=user.user_id if user else 1,
                    username=user.username if user else "Admin",
                    reason=reason
                )
                dialog.destroy()
                self.refresh()
                Toast(self, f"Slot {slot.slot_id} updated to ₹{new_rate:.2f} ({new_cat})", level="success").pack(pady=4)
            except (ValueError, ParkSmartError) as e:
                err_lbl.configure(text=str(e))
            except Exception as e:
                err_lbl.configure(text=f"Error: {str(e)}")

        ctk.CTkButton(
            dialog, text="Save Price Changes", font=FONTS["body_bold"],
            height=38, width=320, command=save_price
        ).pack(pady=(0, 20))

    # =========================================================================
    # DIALOG: ADJUST TOTAL CAPACITY
    # =========================================================================
    def _open_capacity_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Adjust Total Parking Capacity")
        dialog.geometry("420x360")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        current_cap = self.capacity_service.get_current_capacity()

        ctk.CTkLabel(dialog, text="Configure Capacity", font=FONTS["title"]).pack(pady=(20, 4))
        ctk.CTkLabel(
            dialog,
            text=f"Current Total Capacity: {current_cap} slots",
            font=FONTS["body_bold"],
            text_color="#3B82F6"
        ).pack(pady=(0, 14))

        notice = ctk.CTkLabel(
            dialog,
            text="Safety Rules (TQM Q09):\n"
                 "• Increasing creates new sequential slots (e.g. P021, P022).\n"
                 "• Reducing will safely fail if any target slot is currently occupied.\n"
                 "• Historical parking records are always preserved.",
            font=FONTS["caption"],
            text_color=("gray60", "gray70"),
            justify="left"
        )
        notice.pack(padx=24, pady=(0, 16))

        ctk.CTkLabel(dialog, text="New Capacity (1 - 500)", font=FONTS["body_bold"], anchor="w").pack(padx=40, anchor="w")
        cap_entry = ctk.CTkEntry(dialog, width=340)
        cap_entry.insert(0, str(current_cap))
        cap_entry.pack(pady=(4, 14))

        err_lbl = ctk.CTkLabel(dialog, text="", text_color="#EF4444", font=FONTS["caption"], wraplength=340)
        err_lbl.pack(pady=(0, 8))

        def apply_capacity():
            err_lbl.configure(text="")
            try:
                val = int(cap_entry.get().strip())
                user = self.auth_service.session.current_user
                res = self.capacity_service.update_capacity(
                    new_capacity=val,
                    admin_user_id=user.user_id if user else 1,
                    username=user.username if user else "Admin"
                )
                dialog.destroy()
                self.refresh()
                Toast(self, res["message"], level="success").pack(pady=4)
            except (CapacityError, ValidationError, ParkSmartError) as e:
                err_lbl.configure(text=str(e))
            except Exception as e:
                err_lbl.configure(text=f"Unexpected error: {str(e)}")

        ctk.CTkButton(
            dialog, text="Apply Capacity Change", font=FONTS["body_bold"],
            height=40, width=340, fg_color="#10B981", hover_color="#059669",
            command=apply_capacity
        ).pack(pady=(0, 20))

