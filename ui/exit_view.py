"""
ParkSmart — Vehicle Exit, Billing & Receipt View
================================================
Search active parking sessions by vehicle registration or slot number,
calculate duration and charges, release slot, and generate thermal receipts.
"""

import tkinter as tk
import customtkinter as ctk
from config.settings import CURRENCY_SYMBOL
from config.theme import FONTS
from services.parking_service import ParkingService
from services.auth_service import AuthService
from database.connection import get_connection
from utils.exceptions import ValidationError, ParkSmartError
from ui.components.toast import Toast


class VehicleExitView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, on_exit_completed=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.on_exit_completed = on_exit_completed
        self.conn = get_connection()
        self.parking_service = ParkingService(self.conn)

        self.current_record = None
        self.current_summary = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_search_bar()
        self._build_details_container()

    # =========================================================================
    # SEARCH BAR
    # =========================================================================
    def _build_search_bar(self):
        search_card = ctk.CTkFrame(self, corner_radius=12)
        search_card.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        search_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(search_card, text="💳  Vehicle Exit & Checkout", font=FONTS["title"]).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(16, 4)
        )
        ctk.CTkLabel(
            search_card,
            text="Search active vehicles by registration number or assigned slot ID.",
            font=FONTS["caption"],
            text_color=("gray60", "gray70")
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 12))

        search_input_frame = ctk.CTkFrame(search_card, fg_color="transparent")
        search_input_frame.grid(row=2, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 16))
        search_input_frame.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            search_input_frame,
            height=42,
            font=FONTS["body"],
            placeholder_text="Enter Registration Number (e.g. MH12AB1234) or Slot (e.g. P005)"
        )
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.search_entry.bind("<Return>", lambda e: self._handle_search())

        self.search_btn = ctk.CTkButton(
            search_input_frame,
            text="Search Vehicle",
            font=FONTS["body_bold"],
            width=140,
            height=42,
            command=self._handle_search
        )
        self.search_btn.grid(row=0, column=1)

    # =========================================================================
    # DETAILS & BILLING CONTAINER
    # =========================================================================
    def _build_details_container(self):
        self.details_frame = ctk.CTkFrame(self, corner_radius=14)
        self.details_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self.details_frame.grid_columnconfigure(0, weight=1)
        self.details_frame.grid_columnconfigure(1, weight=1)

        self.empty_label = ctk.CTkLabel(
            self.details_frame,
            text="🔍  Search for an active vehicle above to calculate charges and checkout.",
            font=FONTS["body"],
            text_color=("gray60", "gray70")
        )
        self.empty_label.grid(row=0, column=0, columnspan=2, pady=60)

    def _handle_search(self):
        query = self.search_entry.get().strip()
        if not query:
            return

        record = self.parking_service.search_active_vehicle(query)
        if not record:
            self._render_not_found(query)
            return

        summary = self.parking_service.prepare_exit_summary(record.record_id)
        self.current_record = record
        self.current_summary = summary
        self._render_checkout_card(record, summary)

    def _render_not_found(self, query: str):
        for w in self.details_frame.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.details_frame,
            text=f"No active parking session found for '{query}'.\nCheck the registration number or verify if vehicle has already exited.",
            font=FONTS["body_bold"],
            text_color="#EF4444"
        ).grid(row=0, column=0, columnspan=2, pady=50)

    def _render_checkout_card(self, record, summary):
        for w in self.details_frame.winfo_children():
            w.destroy()

        bill = summary["bill"]

        # Left Column: Vehicle & Entry Details
        left_col = ctk.CTkFrame(self.details_frame, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=24, pady=20)

        ctk.CTkLabel(left_col, text="Vehicle Information", font=FONTS["section"]).pack(anchor="w", pady=(0, 10))
        
        info_items = [
            ("Vehicle Number:", record.vehicle_number),
            ("Vehicle Type:", record.vehicle_type),
            ("Assigned Slot:", f"{record.slot_id}"),
            ("Customer Name:", record.customer_name or "Not Provided"),
            ("Phone Number:", record.customer_phone or "Not Provided"),
            ("Entry Time:", record.entry_time),
            ("Attendant:", record.entry_by_username or "System"),
        ]
        for label, val in info_items:
            row_box = ctk.CTkFrame(left_col, fg_color="transparent")
            row_box.pack(fill="x", pady=2)
            ctk.CTkLabel(row_box, text=label, font=FONTS["caption"], text_color=("gray60", "gray70")).pack(side="left")
            ctk.CTkLabel(row_box, text=str(val), font=FONTS["body_bold"]).pack(side="right")

        # Right Column: Duration & Billing Summary
        right_col = ctk.CTkFrame(self.details_frame, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=24, pady=20)

        ctk.CTkLabel(right_col, text="Billing Summary", font=FONTS["section"]).pack(anchor="w", pady=(0, 10))

        billing_items = [
            ("Parking Duration:", summary["duration_formatted"]),
            ("Base Slot Rate:", f"{CURRENCY_SYMBOL}{record.hourly_rate_applied:.2f}/hr"),
            ("Vehicle Multiplier:", f"{bill['vehicle_multiplier']:.1f}x"),
            ("Effective Hourly Rate:", f"{CURRENCY_SYMBOL}{bill['effective_hourly_rate']:.2f}/hr"),
            ("Chargeable Hours:", f"{bill['chargeable_hours']} hr(s)"),
            ("Subtotal:", f"{CURRENCY_SYMBOL}{bill['subtotal']:.2f}"),
        ]
        for label, val in billing_items:
            row_box = ctk.CTkFrame(right_col, fg_color="transparent")
            row_box.pack(fill="x", pady=2)
            ctk.CTkLabel(row_box, text=label, font=FONTS["caption"], text_color=("gray60", "gray70")).pack(side="left")
            ctk.CTkLabel(row_box, text=str(val), font=FONTS["body_bold"]).pack(side="right")

        # Big Total Banner
        total_frame = ctk.CTkFrame(right_col, corner_radius=10, fg_color=("#E5E7EB", "#111827"))
        total_frame.pack(fill="x", pady=(12, 16))

        ctk.CTkLabel(total_frame, text="TOTAL CHARGES DUE", font=FONTS["caption"]).pack(pady=(8, 0))
        ctk.CTkLabel(
            total_frame,
            text=f"{CURRENCY_SYMBOL}{bill['total_amount']:.2f}",
            font=FONTS["stat_number"],
            text_color="#10B981"
        ).pack(pady=(0, 8))

        # Checkout Button
        checkout_btn = ctk.CTkButton(
            right_col,
            text="Confirm Checkout & Print Receipt",
            height=44,
            font=FONTS["body_bold"],
            fg_color="#10B981",
            hover_color="#059669",
            command=self._handle_process_checkout
        )
        checkout_btn.pack(fill="x")

    def _handle_process_checkout(self):
        if not self.current_record:
            return

        user = self.auth_service.session.current_user
        user_id = user.user_id if user else 1
        username = user.username if user else "Attendant"

        try:
            result = self.parking_service.process_exit(
                record_id=self.current_record.record_id,
                user_id=user_id,
                username=username
            )
            # Open Receipt Dialog
            self._show_receipt_dialog(result["receipt_text"])

            # Reset search & card
            self.search_entry.delete(0, "end")
            self.current_record = None
            self.current_summary = None
            self._build_details_container()

            Toast(self, f"Vehicle checkout complete! Slot {result['slot_id']} is now available.", level="success").grid(row=2, column=0, pady=10)

            if self.on_exit_completed:
                self.on_exit_completed(result)

        except (ValidationError, ParkSmartError) as e:
            Toast(self, str(e), level="error").grid(row=2, column=0, pady=10)
        except Exception as e:
            Toast(self, f"Checkout failed: {str(e)}", level="error").grid(row=2, column=0, pady=10)

    # =========================================================================
    # THERMAL RECEIPT DIALOG MODAL
    # =========================================================================
    def _show_receipt_dialog(self, receipt_text: str):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Parking Receipt")
        dialog.geometry("440x520")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="🧾  Customer Receipt", font=FONTS["title"]).pack(pady=(16, 4))

        # Receipt Monospaced Textbox
        tb = ctk.CTkTextbox(dialog, font=FONTS["receipt_mono"], height=380, width=380)
        tb.pack(padx=20, pady=(4, 14))
        tb.insert("1.0", receipt_text)
        tb.configure(state="disabled")

        ctk.CTkButton(
            dialog, text="Close Receipt", font=FONTS["body_bold"],
            height=36, width=380, command=dialog.destroy
        ).pack(pady=(0, 16))

    def refresh(self):
        """Hook called when view becomes visible."""
        pass

