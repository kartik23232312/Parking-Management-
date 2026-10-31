"""
ParkSmart — Reports & Executive Analytics View
==============================================
Financial performance dashboards, 7-day revenue trend vector bar chart,
vehicle-type distribution donut chart, and top parking slots performance.
"""

import os
from tkinter import filedialog
import customtkinter as ctk
from config.settings import CURRENCY_SYMBOL
from config.theme import FONTS, THEMES
from services.report_service import ReportService
from services.auth_service import AuthService
from database.connection import get_connection
from ui.components.stat_card import StatCard
from ui.components.vector_chart import BarChart, DonutChart
from ui.components.toast import Toast


class ReportsView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.conn = get_connection()
        self.report_service = ReportService(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_top_bar()
        self._build_metrics_row()
        self._build_charts_row()
        self._build_top_slots_table()
        self.refresh()

    def _build_top_bar(self):
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(top_bar, text="📈  Reports & Executive Analytics", font=FONTS["title"]).pack(side="left")

        export_btn = ctk.CTkButton(
            top_bar,
            text="📥  Export Financial CSV",
            font=FONTS["body_bold"],
            height=36,
            fg_color="#3B82F6",
            hover_color="#2563EB",
            command=self._handle_export_csv
        )
        export_btn.pack(side="right")

    def _build_metrics_row(self):
        self.metrics_container = ctk.CTkFrame(self, fg_color="transparent")
        self.metrics_container.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for i in range(4):
            self.metrics_container.grid_columnconfigure(i, weight=1)

        self.card_today = StatCard(self.metrics_container, title="Today's Revenue", value="₹0.00", icon="📅", badge_text="TODAY")
        self.card_today.grid(row=0, column=0, padx=6, sticky="ew")

        self.card_week = StatCard(self.metrics_container, title="This Week", value="₹0.00", icon="🗓️", badge_text="7 DAYS")
        self.card_week.grid(row=0, column=1, padx=6, sticky="ew")

        self.card_month = StatCard(self.metrics_container, title="This Month", value="₹0.00", icon="📊", badge_text="MONTH")
        self.card_month.grid(row=0, column=2, padx=6, sticky="ew")

        self.card_all_time = StatCard(self.metrics_container, title="All-Time Revenue", value="₹0.00", icon="💰", badge_text="TOTAL", badge_color="#059669")
        self.card_all_time.grid(row=0, column=3, padx=6, sticky="ew")

    def _build_charts_row(self):
        charts_frame = ctk.CTkFrame(self, fg_color="transparent")
        charts_frame.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        charts_frame.grid_columnconfigure(0, weight=3)
        charts_frame.grid_columnconfigure(1, weight=2)

        # Revenue Bar Chart
        self.revenue_chart = BarChart(charts_frame, title="Daily Revenue Trend (Past 7 Days)")
        self.revenue_chart.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Vehicle Type Donut Chart
        self.vehicle_chart = DonutChart(charts_frame, title="Vehicle Type Distribution")
        self.vehicle_chart.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

    def _build_top_slots_table(self):
        self.slots_card = ctk.CTkFrame(self, corner_radius=12)
        self.slots_card.grid(row=3, column=0, sticky="nsew")
        self.slots_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.slots_card, text="Top Utilized Parking Slots", font=FONTS["section"]).pack(anchor="w", padx=16, pady=(12, 6))

        self.slots_scroll = ctk.CTkScrollableFrame(self.slots_card, height=130, corner_radius=8)
        self.slots_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def refresh(self):
        fin = self.report_service.get_financial_summary()
        self.card_today.update_value(f"{CURRENCY_SYMBOL}{fin['today_revenue']:,.2f}")
        self.card_week.update_value(f"{CURRENCY_SYMBOL}{fin['week_revenue']:,.2f}")
        self.card_month.update_value(f"{CURRENCY_SYMBOL}{fin['month_revenue']:,.2f}")
        self.card_all_time.update_value(f"{CURRENCY_SYMBOL}{fin['total_revenue']:,.2f}")

        # Update Bar Chart
        trend = self.report_service.get_daily_revenue_trend(days=7)
        self.revenue_chart.set_data(
            categories=trend["labels"],
            values=trend["values"],
            bar_color="#3B82F6"
        )

        # Update Donut Chart
        vdist = self.report_service.get_vehicle_type_distribution()
        self.vehicle_chart.set_data(vdist)

        # Render Top Slots Table
        self._render_top_slots()

    def _render_top_slots(self):
        for w in self.slots_scroll.winfo_children():
            w.destroy()

        top_slots = self.report_service.get_most_used_slots(limit=6)
        if not top_slots:
            ctk.CTkLabel(
                self.slots_scroll,
                text="No parking history recorded yet to evaluate slot utilization.",
                font=FONTS["caption"],
                text_color=("gray60", "gray70")
            ).pack(pady=16)
            return

        headers = ["Rank", "Slot ID", "Category", "Total Vehicles Parked", "Revenue Generated"]
        col_widths = [60, 100, 140, 180, 160]

        hdr = ctk.CTkFrame(self.slots_scroll, height=30, fg_color=("#E5E7EB", "#111827"))
        hdr.pack(fill="x", pady=(0, 4))
        for title, w in zip(headers, col_widths):
            ctk.CTkLabel(hdr, text=title, font=FONTS["caption"], width=w, anchor="w").pack(side="left", padx=4)

        for rank, s in enumerate(top_slots, 1):
            row = ctk.CTkFrame(self.slots_scroll, height=32, fg_color="transparent")
            row.pack(fill="x", pady=2)

            ctk.CTkLabel(row, text=f"#{rank}", font=FONTS["caption"], width=col_widths[0], anchor="w").pack(side="left", padx=4)
            ctk.CTkLabel(row, text=s["slot_id"], font=FONTS["body_bold"], width=col_widths[1], anchor="w").pack(side="left", padx=4)
            ctk.CTkLabel(row, text=s["category"], font=FONTS["caption"], width=col_widths[2], anchor="w").pack(side="left", padx=4)
            ctk.CTkLabel(row, text=f"{s['total_uses']} vehicles", font=FONTS["body"], width=col_widths[3], anchor="w").pack(side="left", padx=4)
            ctk.CTkLabel(row, text=f"{CURRENCY_SYMBOL}{s['revenue_generated']:,.2f}", font=FONTS["body_bold"], text_color="#10B981", width=col_widths[4], anchor="w").pack(side="left", padx=4)

    def on_theme_changed(self):
        self.revenue_chart.redraw()
        self.vehicle_chart.redraw()

    def _handle_export_csv(self):
        try:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Save Financial Analytics Report CSV"
            )
            if not file_path:
                return

            saved_path = self.report_service.export_summary_csv(filepath=file_path)
            Toast(self, f"Financial report exported successfully to {os.path.basename(saved_path)}", level="success").pack(pady=4)
        except Exception as e:
            Toast(self, f"Export failed: {str(e)}", level="error").pack(pady=4)

