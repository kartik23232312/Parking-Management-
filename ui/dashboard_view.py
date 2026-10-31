"""
ParkSmart — Interactive Executive Dashboard View
================================================
Displays real-time KPIs from SQLite: total capacity, live occupancy rates,
today's vehicle movements, revenue counters, native vector occupancy donut chart,
and recent parking transactions.
"""

import customtkinter as ctk
from config.settings import CURRENCY_SYMBOL
from config.theme import FONTS
from services.parking_service import ParkingService
from services.auth_service import AuthService
from database.connection import get_connection
from ui.components.stat_card import StatCard
from ui.components.vector_chart import DonutChart
from utils.helpers import format_duration, format_currency


class DashboardView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, on_navigate=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.on_navigate = on_navigate
        self.conn = get_connection()
        self.parking_service = ParkingService(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_kpi_cards()
        self._build_charts_and_actions()
        self._build_recent_activity_stream()
        self.refresh()

    # =========================================================================
    # ROW 0: KPI METRIC CARDS
    # =========================================================================
    def _build_kpi_cards(self):
        self.kpi_container = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_container.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        for col in range(5):
            self.kpi_container.grid_columnconfigure(col, weight=1)

        self.card_total = StatCard(self.kpi_container, title="Total Slots", value="0", icon="🅿️", badge_text="CAPACITY")
        self.card_total.grid(row=0, column=0, padx=6, sticky="ew")

        self.card_available = StatCard(self.kpi_container, title="Available", value="0", icon="🟢", badge_text="READY", badge_color="#10B981")
        self.card_available.grid(row=0, column=1, padx=6, sticky="ew")

        self.card_occupied = StatCard(self.kpi_container, title="Occupied", value="0", icon="🔴", badge_text="IN USE", badge_color="#EF4444")
        self.card_occupied.grid(row=0, column=2, padx=6, sticky="ew")

        self.card_entries = StatCard(self.kpi_container, title="Today's Entries", value="0", icon="🚗", badge_text="TODAY")
        self.card_entries.grid(row=0, column=3, padx=6, sticky="ew")

        self.card_revenue = StatCard(self.kpi_container, title="Today's Revenue", value="₹0", icon="💰", badge_text="EARNED", badge_color="#059669")
        self.card_revenue.grid(row=0, column=4, padx=6, sticky="ew")

    # =========================================================================
    # ROW 1: VECTOR DONUT CHART & QUICK ACTION TILES
    # =========================================================================
    def _build_charts_and_actions(self):
        middle_frame = ctk.CTkFrame(self, fg_color="transparent")
        middle_frame.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        middle_frame.grid_columnconfigure(0, weight=3)
        middle_frame.grid_columnconfigure(1, weight=2)

        # Occupancy Donut Chart
        self.occupancy_chart = DonutChart(middle_frame, title="Real-Time Parking Occupancy")
        self.occupancy_chart.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Quick Actions Card
        actions_card = ctk.CTkFrame(middle_frame, corner_radius=12)
        actions_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        ctk.CTkLabel(actions_card, text="Quick Operations", font=FONTS["section"]).pack(anchor="w", padx=16, pady=(14, 8))

        btn_entry = ctk.CTkButton(
            actions_card,
            text="🚗  Register Vehicle Entry",
            font=FONTS["body_bold"],
            height=38,
            fg_color="#10B981",
            hover_color="#059669",
            command=lambda: self._trigger_nav("entry")
        )
        btn_entry.pack(fill="x", padx=16, pady=4)

        btn_exit = ctk.CTkButton(
            actions_card,
            text="💳  Vehicle Exit & Checkout",
            font=FONTS["body_bold"],
            height=38,
            fg_color="#3B82F6",
            hover_color="#2563EB",
            command=lambda: self._trigger_nav("exit")
        )
        btn_exit.pack(fill="x", padx=16, pady=4)

        btn_slots = ctk.CTkButton(
            actions_card,
            text="🅿️  View All Parking Slots",
            font=FONTS["body_bold"],
            height=38,
            fg_color=("#E5E7EB", "#374151"),
            text_color=("gray20", "gray90"),
            hover_color=("#D1D5DB", "#4B5563"),
            command=lambda: self._trigger_nav("slots")
        )
        btn_slots.pack(fill="x", padx=16, pady=4)

    # =========================================================================
    # ROW 2: RECENT ACTIVITY STREAM TABLE
    # =========================================================================
    def _build_recent_activity_stream(self):
        activity_card = ctk.CTkFrame(self, corner_radius=12)
        activity_card.grid(row=2, column=0, sticky="nsew")
        activity_card.grid_columnconfigure(0, weight=1)
        activity_card.grid_rowconfigure(1, weight=1)

        # Header
        top_bar = ctk.CTkFrame(activity_card, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))

        ctk.CTkLabel(top_bar, text="Recent Parking Activities", font=FONTS["section"]).pack(side="left")

        view_all_btn = ctk.CTkButton(
            top_bar,
            text="View All Records →",
            font=FONTS["caption"],
            width=110,
            height=28,
            fg_color="transparent",
            text_color="#3B82F6",
            command=lambda: self._trigger_nav("records")
        )
        view_all_btn.pack(side="right")

        # Scrollable table container
        self.stream_scroll = ctk.CTkScrollableFrame(activity_card, corner_radius=8, height=180)
        self.stream_scroll.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

    def refresh(self):
        """Fetches fresh metrics directly from SQLite and updates cards and chart."""
        metrics = self.parking_service.get_dashboard_metrics()

        # Update KPI cards
        self.card_total.update_value(str(metrics["total_slots"]))
        self.card_available.update_value(str(metrics["available_slots"]))
        self.card_occupied.update_value(
            str(metrics["occupied_slots"]),
            new_badge=f"{metrics['occupancy_percentage']:.0f}% IN USE"
        )
        self.card_entries.update_value(str(metrics["entries_today"]))
        self.card_revenue.update_value(f"{CURRENCY_SYMBOL}{metrics['revenue_today']:,.2f}")

        # Update Occupancy Donut Chart
        self.occupancy_chart.set_data({
            "Available": (metrics["available_slots"], "#10B981"),
            "Occupied": (metrics["occupied_slots"], "#EF4444"),
            "Reserved": (metrics["reserved_slots"], "#F59E0B"),
            "Maintenance": (metrics["maintenance_slots"], "#6B7280"),
        })

        # Render recent stream
        self._render_recent_records(metrics["recent_records"])

    def _render_recent_records(self, records):
        for w in self.stream_scroll.winfo_children():
            w.destroy()

        if not records:
            ctk.CTkLabel(
                self.stream_scroll,
                text="No recent parking activities recorded yet.",
                font=FONTS["caption"],
                text_color=("gray60", "gray70")
            ).pack(pady=20)
            return

        for rec in records:
            is_active = rec.exit_time is None
            badge_color = "#10B981" if is_active else "#6B7280"
            badge_text = "PARKED" if is_active else "EXITED"

            row = ctk.CTkFrame(self.stream_scroll, fg_color="transparent", height=32)
            row.pack(fill="x", pady=2)

            # Left: Icon & Vehicle Reg
            ctk.CTkLabel(
                row,
                text="🚗" if rec.vehicle_type == "Car" else "🛵",
                font=("Segoe UI Emoji", 14),
                width=24
            ).pack(side="left", padx=(4, 6))

            ctk.CTkLabel(
                row,
                text=f"{rec.vehicle_number} ({rec.vehicle_type})",
                font=FONTS["body_bold"]
            ).pack(side="left", padx=(0, 10))

            # Center: Slot
            ctk.CTkLabel(
                row,
                text=f"Slot: {rec.slot_id}",
                font=FONTS["caption"],
                text_color=("gray60", "gray70")
            ).pack(side="left")

            # Right: Status Badge & Time
            time_display = rec.entry_time[11:16]
            ctk.CTkLabel(
                row,
                text=f"at {time_display}",
                font=FONTS["caption"],
                text_color=("gray50", "gray70")
            ).pack(side="right", padx=(8, 4))

            ctk.CTkLabel(
                row,
                text=f" {badge_text} ",
                font=FONTS["badge"],
                fg_color=badge_color,
                text_color="#FFFFFF",
                corner_radius=4
            ).pack(side="right")

    def _trigger_nav(self, target: str):
        if self.on_navigate:
            self.on_navigate(target)

    def on_theme_changed(self):
        """Redraws the donut vector chart on theme change."""
        self.occupancy_chart.redraw()

