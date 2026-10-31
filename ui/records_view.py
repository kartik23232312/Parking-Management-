"""
ParkSmart — Parking Records and Historical Logs View
===================================================
Searchable, filterable table of all vehicle parking transactions with CSV export
and detailed transaction inspector modal.
"""

import os
from tkinter import filedialog, messagebox
import customtkinter as ctk
from config.settings import CURRENCY_SYMBOL
from config.theme import FONTS, THEMES
from services.parking_service import ParkingService
from services.auth_service import AuthService
from database.connection import get_connection
from database.repositories import ParkingRecordRepository
from utils.helpers import format_duration
from ui.components.toast import Toast


class RecordsView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.conn = get_connection()
        self.parking_service = ParkingService(self.conn)
        self.record_repo = ParkingRecordRepository(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_toolbar()
        self._build_table_container()
        self.refresh()

    def _build_toolbar(self):
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        toolbar.grid_columnconfigure(0, weight=1)

        # Left Filters
        left_filters = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_filters.grid(row=0, column=0, sticky="w")

        # Search box
        self.search_entry = ctk.CTkEntry(
            left_filters,
            width=200,
            placeholder_text="Search vehicle no..."
        )
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<Return>", lambda e: self.refresh())

        # Status filter
        ctk.CTkLabel(left_filters, text="Status:", font=FONTS["body_bold"]).pack(side="left", padx=(0, 6))
        self.status_filter = ctk.CTkComboBox(
            left_filters,
            values=["All", "Active Only", "Exited Only"],
            width=120,
            command=lambda v: self.refresh()
        )
        self.status_filter.set("All")
        self.status_filter.pack(side="left", padx=(0, 12))

        # Filter button
        filter_btn = ctk.CTkButton(
            left_filters,
            text="Filter",
            width=70,
            command=self.refresh
        )
        filter_btn.pack(side="left")

        # Right Actions: Export CSV
        right_actions = ctk.CTkFrame(toolbar, fg_color="transparent")
        right_actions.grid(row=0, column=1, sticky="e")

        export_btn = ctk.CTkButton(
            right_actions,
            text="📥 Export to CSV",
            font=FONTS["body_bold"],
            fg_color="#3B82F6",
            hover_color="#2563EB",
            command=self._handle_export_csv
        )
        export_btn.pack(side="right")

    def _build_table_container(self):
        self.table_scroll = ctk.CTkScrollableFrame(self, corner_radius=12)
        self.table_scroll.grid(row=2, column=0, sticky="nsew")
        self.table_scroll.grid_columnconfigure(0, weight=1)

    def refresh(self):
        for w in self.table_scroll.winfo_children():
            w.destroy()

        v_search = self.search_entry.get().strip()
        status_mode = self.status_filter.get()
        api_filter = "all"
        if status_mode == "Active Only":
            api_filter = "active"
        elif status_mode == "Exited Only":
            api_filter = "exited"

        records = self.record_repo.list_records(
            status_filter=api_filter,
            vehicle_search=v_search,
            limit=250
        )

        # Header Row
        headers = ["ID", "Vehicle No", "Type", "Slot", "Entry Time", "Exit Time", "Duration", "Total Fee", "Receipt", "Status"]
        col_widths = [45, 120, 80, 65, 140, 140, 90, 85, 130, 90]

        hdr_frame = ctk.CTkFrame(self.table_scroll, height=36, corner_radius=6, fg_color=("#E5E7EB", "#111827"))
        hdr_frame.pack(fill="x", pady=(0, 4))
        
        for idx, (title, w) in enumerate(zip(headers, col_widths)):
            lbl = ctk.CTkLabel(hdr_frame, text=title, font=FONTS["caption"], width=w, anchor="w" if idx > 0 else "center")
            lbl.pack(side="left", padx=4, pady=6)

        if not records:
            ctk.CTkLabel(
                self.table_scroll,
                text="No parking records found matching your search.",
                font=FONTS["body"],
                text_color=("gray60", "gray70")
            ).pack(pady=40)
            return

        mode = ctk.get_appearance_mode().lower()
        row_even = THEMES[mode]["table_row_even"]
        row_odd = THEMES[mode]["table_row_odd"]

        for idx, rec in enumerate(records):
            bg = row_even if idx % 2 == 0 else row_odd
            row = ctk.CTkFrame(self.table_scroll, height=36, corner_radius=4, fg_color=bg)
            row.pack(fill="x", pady=1)

            # Values
            is_active = rec.exit_time is None
            status_badge = "🟢 Parked" if is_active else "⚪ Exited"
            dur_str = format_duration(rec.total_duration_minutes) if rec.total_duration_minutes is not None else "-"
            fee_str = f"{CURRENCY_SYMBOL}{rec.total_amount:.2f}" if rec.total_amount is not None else "-"

            vals = [
                (str(rec.record_id), col_widths[0], "center"),
                (rec.vehicle_number, col_widths[1], "w"),
                (rec.vehicle_type, col_widths[2], "w"),
                (rec.slot_id, col_widths[3], "w"),
                (rec.entry_time[:16], col_widths[4], "w"),
                (rec.exit_time[:16] if rec.exit_time else "Active", col_widths[5], "w"),
                (dur_str, col_widths[6], "w"),
                (fee_str, col_widths[7], "w"),
                (rec.receipt_number or "-", col_widths[8], "w"),
                (status_badge, col_widths[9], "w"),
            ]
            for val, w, anch in vals:
                lbl = ctk.CTkLabel(row, text=val, font=FONTS["caption"], width=w, anchor=anch)
                lbl.pack(side="left", padx=4, pady=4)

    def _handle_export_csv(self):
        try:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Save Parking Records CSV"
            )
            if not file_path:
                return

            saved_path = self.parking_service.export_records_to_csv(filepath=file_path)
            Toast(self, f"Records exported successfully to {os.path.basename(saved_path)}", level="success").grid(row=3, column=0, pady=10)
        except Exception as e:
            Toast(self, f"Export failed: {str(e)}", level="error").grid(row=3, column=0, pady=10)

