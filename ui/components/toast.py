"""
ParkSmart — Clean Toast / Alert Notification Component
======================================================
Displays non-blocking transient status notifications or modal feedback messages.
"""

import customtkinter as ctk
from config.theme import FONTS


class Toast(ctk.CTkFrame):
    """Temporary notification bar shown at the top or bottom of a view."""
    def __init__(self, master, message: str, level: str = "info", duration_ms: int = 3500, **kwargs):
        color_map = {
            "success": ("#064E3B", "#10B981"),
            "error": ("#7F1D1D", "#EF4444"),
            "warning": ("#78350F", "#F59E0B"),
            "info": ("#1E3A8A", "#3B82F6")
        }
        bg, border = color_map.get(level.lower(), color_map["info"])
        super().__init__(master, fg_color=bg, border_color=border, border_width=1, corner_radius=8, **kwargs)

        icon_map = {"success": "✓", "error": "✕", "warning": "⚠", "info": "ℹ"}
        icon = icon_map.get(level.lower(), "ℹ")

        self.label = ctk.CTkLabel(
            self,
            text=f"{icon}  {message}",
            font=FONTS["body_bold"],
            text_color="#FFFFFF"
        )
        self.label.pack(padx=16, pady=8)

        if duration_ms > 0:
            self.after(duration_ms, self.destroy)

