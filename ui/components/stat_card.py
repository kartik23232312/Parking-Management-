"""
ParkSmart — Metric Stat Card Component
======================================
Polished dashboard metric card widget showing icon, title, large metric value,
and an optional trend or status badge. Adapts dynamically to Dark/Light themes.
"""

import customtkinter as ctk
from config.theme import FONTS


class StatCard(ctk.CTkFrame):
    def __init__(self, master, title: str, value: str = "0", icon: str = "📌",
                 badge_text: str = "", badge_color: str = "#3B82F6", **kwargs):
        super().__init__(master, corner_radius=12, **kwargs)
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Top row: Title and Icon
        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))
        top_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            top_frame,
            text=title.upper(),
            font=FONTS["caption"],
            text_color=("gray60", "gray70"),
            anchor="w"
        )
        self.title_label.grid(row=0, column=0, sticky="w")

        self.icon_label = ctk.CTkLabel(
            top_frame,
            text=icon,
            font=("Segoe UI Emoji", 18),
            width=28,
            height=28
        )
        self.icon_label.grid(row=0, column=1, sticky="e")

        # Middle row: Main Big Value
        self.value_label = ctk.CTkLabel(
            self,
            text=str(value),
            font=FONTS["stat_number"],
            anchor="w"
        )
        self.value_label.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 6))

        # Bottom row: Optional Badge or Description
        self.bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.bottom_frame.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 14))

        self.badge = None
        if badge_text:
            self.badge = ctk.CTkLabel(
                self.bottom_frame,
                text=f" {badge_text} ",
                font=FONTS["badge"],
                fg_color=badge_color,
                text_color="#FFFFFF",
                corner_radius=6
            )
            self.badge.pack(side="left")

    def update_value(self, new_value: str, new_badge: str = None):
        """Updates the metric value dynamically."""
        self.value_label.configure(text=str(new_value))
        if new_badge and self.badge:
            self.badge.configure(text=f" {new_badge} ")

