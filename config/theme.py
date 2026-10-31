"""
ParkSmart — UI Theme & Styling Configuration
===========================================
Defines complete Dark and Light theme color palettes, card styling,
typography, and color-coded slot status indicators.
"""

# Appearance modes: "dark" or "light"
DEFAULT_THEME = "dark"

THEMES = {
    "dark": {
        "name": "Dark Mode",
        "bg_primary": "#111827",
        "bg_sidebar": "#0B1220",
        "bg_card": "#1F2937",
        "bg_card_secondary": "#283548",
        "border": "#374151",
        "primary": "#3B82F6",
        "primary_hover": "#2563EB",
        "secondary": "#4B5563",
        "secondary_hover": "#374151",
        "success": "#10B981",
        "success_hover": "#059669",
        "warning": "#F59E0B",
        "warning_hover": "#D97706",
        "error": "#EF4444",
        "error_hover": "#DC2626",
        "text_primary": "#F9FAFB",
        "text_secondary": "#9CA3AF",
        "text_muted": "#6B7280",
        "input_bg": "#1F2937",
        "input_border": "#4B5563",
        "table_row_even": "#1F2937",
        "table_row_odd": "#182230",
        "table_header": "#0B1220",
    },
    "light": {
        "name": "Light Mode",
        "bg_primary": "#F3F6FB",
        "bg_sidebar": "#FFFFFF",
        "bg_card": "#FFFFFF",
        "bg_card_secondary": "#F9FAFB",
        "border": "#E5E7EB",
        "primary": "#2563EB",
        "primary_hover": "#1D4ED8",
        "secondary": "#9CA3AF",
        "secondary_hover": "#6B7280",
        "success": "#059669",
        "success_hover": "#047857",
        "warning": "#D97706",
        "warning_hover": "#B45309",
        "error": "#DC2626",
        "error_hover": "#B91C1C",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "text_muted": "#9CA3AF",
        "input_bg": "#FFFFFF",
        "input_border": "#D1D5DB",
        "table_row_even": "#FFFFFF",
        "table_row_odd": "#F9FAFB",
        "table_header": "#E5E7EB",
    }
}

# Color-coded Parking Slot Indicators
SLOT_COLORS = {
    "Available": {
        "dark": {"bg": "#064E3B", "border": "#10B981", "badge": "#10B981", "text": "#ECFDF5"},
        "light": {"bg": "#D1FAE5", "border": "#10B981", "badge": "#059669", "text": "#064E3B"}
    },
    "Occupied": {
        "dark": {"bg": "#7F1D1D", "border": "#EF4444", "badge": "#EF4444", "text": "#FEF2F2"},
        "light": {"bg": "#FEE2E2", "border": "#EF4444", "badge": "#DC2626", "text": "#7F1D1D"}
    },
    "Reserved": {
        "dark": {"bg": "#78350F", "border": "#F59E0B", "badge": "#F59E0B", "text": "#FFFBEB"},
        "light": {"bg": "#FEF3C7", "border": "#F59E0B", "badge": "#D97706", "text": "#78350F"}
    },
    "Maintenance": {
        "dark": {"bg": "#374151", "border": "#6B7280", "badge": "#9CA3AF", "text": "#F3F4F6"},
        "light": {"bg": "#E5E7EB", "border": "#9CA3AF", "badge": "#6B7280", "text": "#1F2937"}
    }
}

# Typography definitions
FONTS = {
    "title": ("Segoe UI", 22, "bold"),
    "subtitle": ("Segoe UI", 16, "bold"),
    "section": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 12),
    "body_bold": ("Segoe UI", 12, "bold"),
    "caption": ("Segoe UI", 10),
    "badge": ("Segoe UI", 10, "bold"),
    "slot_number": ("Segoe UI", 18, "bold"),
    "stat_number": ("Segoe UI", 28, "bold"),
    "receipt_mono": ("Consolas", 11)
}

