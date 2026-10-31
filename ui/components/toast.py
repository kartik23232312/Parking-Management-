"""
ParkSmart — Clean Toast / Alert Notification Component
======================================================
Displays non-blocking transient status notifications or modal feedback messages.
Uses Tkinter's 'place' geometry manager to float on top of views without
conflicting with 'grid' or 'pack' layout managers.
Follows TQM Q09 (Reduce Bugs).
"""

import customtkinter as ctk
from config.theme import FONTS


class Toast(ctk.CTkFrame):
    """Temporary notification banner that floats at top center without geometry manager conflicts."""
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
        self.label.pack(padx=18, pady=8)

        # Float at the top center of master using place (compatible with both grid and pack)
        try:
            self.place(relx=0.5, y=14, anchor="n")
            self.lift()
        except Exception:
            pass

        if duration_ms > 0:
            self.after(duration_ms, self.safe_destroy)

    def pack(self, *args, **kwargs):
        """No-op override to prevent Tkinter TclError with grid-managed parents."""
        pass

    def grid(self, *args, **kwargs):
        """No-op override to prevent Tkinter TclError with pack-managed parents."""
        pass

    def safe_destroy(self):
        """Destroys the toast safely if it still exists."""
        try:
            if self.winfo_exists():
                self.destroy()
        except Exception:
            pass

    @classmethod
    def show(cls, master, message: str, level: str = "info", duration_ms: int = 3500):
        """Convenience factory method to trigger a floating toast."""
        return cls(master, message, level=level, duration_ms=duration_ms)
