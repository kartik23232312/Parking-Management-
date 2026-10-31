"""
ParkSmart — Native Canvas Vector Chart Components
=================================================
High-performance, zero-external-dependency vector charts using Tkinter/CTk Canvas.
Renders smooth Donut and Bar charts with responsive resizing and Dark/Light theme support.
Complies with TQM Q09 (Reduce Bugs) by avoiding heavy C-extension crash points.
"""

import math
import tkinter as tk
import customtkinter as ctk
from config.theme import THEMES, FONTS


class DonutChart(ctk.CTkFrame):
    """
    Renders an interactive, anti-aliased Donut Chart with a center summary
    and color-coded legend.
    """
    def __init__(self, master, title: str = "Parking Occupancy", **kwargs):
        super().__init__(master, corner_radius=12, **kwargs)
        self.title = title
        self.data = {}  # {label: (value, color_hex)}
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header Title
        self.title_label = ctk.CTkLabel(
            self,
            text=self.title,
            font=FONTS["section"],
            anchor="w"
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 6))

        # Chart container with Canvas on left, Legend on right
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_columnconfigure(1, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        # Vector Canvas
        self.canvas = tk.Canvas(
            self.container,
            width=180,
            height=180,
            highlightthickness=0,
            bd=0
        )
        self.canvas.grid(row=0, column=0, padx=8, pady=8)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        # Legend frame
        self.legend_frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.legend_frame.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)

    def set_data(self, data_dict: dict):
        """
        data_dict format:
        { "Available": (15, "#10B981"), "Occupied": (5, "#EF4444"), ... }
        """
        self.data = data_dict
        self.redraw()

    def redraw(self):
        self.canvas.delete("all")
        bg_color = self._get_canvas_bg()
        self.canvas.configure(bg=bg_color)

        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 50 or h < 50:
            w, h = 180, 180

        cx, cy = w / 2, h / 2
        radius = min(w, h) / 2 - 12
        inner_radius = radius * 0.58

        total = sum(v[0] for v in self.data.values()) if self.data else 0

        # Draw segments
        if total == 0:
            # Empty state circle
            empty_color = "#374151" if ctk.get_appearance_mode() == "Dark" else "#E5E7EB"
            self.canvas.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                fill=empty_color, outline=""
            )
            self.canvas.create_oval(
                cx - inner_radius, cy - inner_radius, cx + inner_radius, cy + inner_radius,
                fill=bg_color, outline=""
            )
            text_color = "#9CA3AF" if ctk.get_appearance_mode() == "Dark" else "#6B7280"
            self.canvas.create_text(
                cx, cy, text="No Data",
                fill=text_color, font=("Segoe UI", 11, "bold")
            )
        else:
            start_angle = 90.0
            for label, (value, color) in self.data.items():
                if value <= 0:
                    continue
                extent = (value / total) * 360.0
                self.canvas.create_arc(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    start=start_angle, extent=-extent,
                    fill=color, outline=""
                )
                start_angle -= extent

            # Center hole cutout for Donut effect
            self.canvas.create_oval(
                cx - inner_radius, cy - inner_radius, cx + inner_radius, cy + inner_radius,
                fill=bg_color, outline=""
            )

            # Center text: Total Count
            text_color = "#F9FAFB" if ctk.get_appearance_mode() == "Dark" else "#111827"
            sub_color = "#9CA3AF" if ctk.get_appearance_mode() == "Dark" else "#6B7280"
            self.canvas.create_text(
                cx, cy - 8,
                text=str(total),
                fill=text_color,
                font=("Segoe UI", 16, "bold")
            )
            self.canvas.create_text(
                cx, cy + 12,
                text="TOTAL",
                fill=sub_color,
                font=("Segoe UI", 8, "bold")
            )

        # Update Legend
        self._update_legend(total)

    def _get_canvas_bg(self) -> str:
        mode = ctk.get_appearance_mode().lower()
        return THEMES.get(mode, THEMES["dark"])["bg_card"]

    def _update_legend(self, total: int):
        for widget in self.legend_frame.winfo_children():
            widget.destroy()

        row = 0
        for label, (val, color) in self.data.items():
            pct = (val / total * 100) if total > 0 else 0
            row_frame = ctk.CTkFrame(self.legend_frame, fg_color="transparent")
            row_frame.pack(fill="x", pady=3)

            # Color dot indicator
            dot = ctk.CTkLabel(
                row_frame,
                text="●",
                font=("Segoe UI", 14),
                text_color=color,
                width=16
            )
            dot.pack(side="left", padx=(0, 6))

            # Label text
            lbl = ctk.CTkLabel(
                row_frame,
                text=f"{label}:",
                font=FONTS["caption"],
                text_color=("gray60", "gray80")
            )
            lbl.pack(side="left")

            # Value & % text
            val_lbl = ctk.CTkLabel(
                row_frame,
                text=f" {val} ({pct:.0f}%)",
                font=FONTS["body_bold"]
            )
            val_lbl.pack(side="right")
            row += 1


class BarChart(ctk.CTkFrame):
    """
    Renders a responsive vertical bar chart for revenue or vehicle statistics.
    """
    def __init__(self, master, title: str = "Statistics", **kwargs):
        super().__init__(master, corner_radius=12, **kwargs)
        self.title = title
        self.categories = []
        self.values = []
        self.bar_color = "#3B82F6"

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header Title
        self.title_label = ctk.CTkLabel(
            self,
            text=self.title,
            font=FONTS["section"],
            anchor="w"
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 6))

        # Canvas
        self.canvas = tk.Canvas(
            self,
            height=180,
            highlightthickness=0,
            bd=0
        )
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))
        self.canvas.bind("<Configure>", lambda e: self.redraw())

    def set_data(self, categories: list, values: list, bar_color: str = "#3B82F6"):
        self.categories = categories
        self.values = values
        self.bar_color = bar_color
        self.redraw()

    def redraw(self):
        self.canvas.delete("all")
        bg_color = THEMES.get(ctk.get_appearance_mode().lower(), THEMES["dark"])["bg_card"]
        self.canvas.configure(bg=bg_color)

        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 100 or h < 50:
            return

        margin_left = 36
        margin_right = 20
        margin_top = 20
        margin_bottom = 30

        chart_w = w - margin_left - margin_right
        chart_h = h - margin_top - margin_bottom

        if not self.values or max(self.values, default=0) == 0:
            text_color = "#9CA3AF" if ctk.get_appearance_mode() == "Dark" else "#6B7280"
            self.canvas.create_text(
                w / 2, h / 2, text="No Data Available",
                fill=text_color, font=("Segoe UI", 11)
            )
            return

        max_val = max(self.values)
        n = len(self.categories)
        bar_slot_w = chart_w / n
        bar_w = min(bar_slot_w * 0.55, 40)

        # Draw baseline
        line_color = "#374151" if ctk.get_appearance_mode() == "Dark" else "#E5E7EB"
        self.canvas.create_line(
            margin_left, margin_top + chart_h,
            w - margin_right, margin_top + chart_h,
            fill=line_color, width=1
        )

        text_color = "#F9FAFB" if ctk.get_appearance_mode() == "Dark" else "#111827"
        sub_color = "#9CA3AF" if ctk.get_appearance_mode() == "Dark" else "#6B7280"

        for i, (cat, val) in enumerate(zip(self.categories, self.values)):
            x_center = margin_left + (i + 0.5) * bar_slot_w
            x1 = x_center - bar_w / 2
            x2 = x_center + bar_w / 2

            bar_height = (val / max_val) * (chart_h - 15) if max_val > 0 else 0
            y1 = margin_top + chart_h - bar_height
            y2 = margin_top + chart_h

            # Draw bar rectangle
            self.canvas.create_rectangle(
                x1, y1, x2, y2,
                fill=self.bar_color, outline=""
            )

            # Value text above bar
            self.canvas.create_text(
                x_center, y1 - 8,
                text=str(val),
                fill=text_color,
                font=("Segoe UI", 9, "bold")
            )

            # Category text below baseline
            self.canvas.create_text(
                x_center, margin_top + chart_h + 14,
                text=str(cat)[:8],
                fill=sub_color,
                font=("Segoe UI", 9)
            )

