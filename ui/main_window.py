"""
ParkSmart — Main Application Window & Navigation
===============================================
Polished desktop layout with professional sidebar navigation, top header bar,
role-aware navigation filtering, and instantaneous Dark/Light theme switching.
"""

import customtkinter as ctk
from config.settings import APP_NAME, APP_SUBTITLE, APP_VERSION, QUALITY_GOAL
from config.theme import THEMES, FONTS
from services.auth_service import AuthService
from database.repositories import SettingsRepository
from database.connection import get_connection


class MainWindow(ctk.CTk):
    def __init__(self, auth_service: AuthService, on_logout_callback):
        super().__init__()
        self.auth_service = auth_service
        self.on_logout_callback = on_logout_callback
        self.current_user = self.auth_service.session.current_user

        # Window settings
        self.title(f"{APP_NAME} — {APP_SUBTITLE} [{QUALITY_GOAL}]")
        self.geometry("1240x780")
        self.minsize(1050, 680)

        # Database settings repository for theme persistence
        self.conn = get_connection()
        self.settings_repo = SettingsRepository(self.conn)

        # Apply saved appearance mode
        saved_theme = self.settings_repo.get("theme", "dark")
        self.current_theme = saved_theme
        ctk.set_appearance_mode(saved_theme)

        # Layout configuration
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Active views cache
        self.views = {}
        self.nav_buttons = {}
        self.active_view_name = None

        # Build UI Elements
        self._build_sidebar()
        self._build_topbar()
        self._build_content_area()

    # =========================================================================
    # SIDEBAR NAVIGATION
    # =========================================================================
    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        self.sidebar.grid_rowconfigure(10, weight=1)

        # Brand Logo & Title
        brand_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_frame.grid(row=0, column=0, padx=18, pady=(20, 24), sticky="ew")

        logo_lbl = ctk.CTkLabel(brand_frame, text="🅿️", font=("Segoe UI Emoji", 26))
        logo_lbl.pack(side="left", padx=(0, 10))

        title_box = ctk.CTkFrame(brand_frame, fg_color="transparent")
        title_box.pack(side="left", fill="both")

        ctk.CTkLabel(title_box, text=APP_NAME, font=FONTS["title"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(
            title_box,
            text=f"v{APP_VERSION} • Q09",
            font=FONTS["caption"],
            text_color=("#4B5563", "gray70"),
            anchor="w"
        ).pack(anchor="w")

        # Navigation items: (key, label, icon, admin_only)
        nav_items = [
            ("dashboard", "Dashboard", "📊", False),
            ("entry", "Vehicle Entry", "🚗", False),
            ("exit", "Vehicle Exit & Bill", "💳", False),
            ("slots", "Slots & Pricing", "🅿️", False),
            ("records", "Records & History", "📋", False),
            ("employees", "Employees", "👥", True),
            ("bug_tracker", "Bug Tracker (Q09)", "🐛", False),
            ("reports", "Reports & Analytics", "📈", True),
        ]

        row = 1
        is_admin = self.auth_service.session.is_admin

        for key, label, icon, admin_only in nav_items:
            # If item is admin_only and current user is not admin, skip or disable
            if admin_only and not is_admin:
                continue

            btn = ctk.CTkButton(
                self.sidebar,
                text=f"  {icon}   {label}",
                font=FONTS["body_bold"],
                height=42,
                anchor="w",
                fg_color="transparent",
                text_color=("#111827", "#E5E7EB"),
                hover_color=("#E5E7EB", "#1F2937"),
                command=lambda k=key: self.navigate_to(k)
            )
            btn.grid(row=row, column=0, padx=14, pady=4, sticky="ew")
            self.nav_buttons[key] = btn
            row += 1

        # Sidebar Footer: Quality Status & DB Connected Indicator
        footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer.grid(row=11, column=0, padx=16, pady=16, sticky="ew")

        status_box = ctk.CTkFrame(footer, corner_radius=8, fg_color=("#E5E7EB", "#1F2937"))
        status_box.pack(fill="x", pady=4)

        status_lbl = ctk.CTkLabel(
            status_box,
            text="● SQLite Engine Active",
            font=FONTS["caption"],
            text_color="#10B981"
        )
        status_lbl.pack(padx=10, pady=4)

    # =========================================================================
    # TOP HEADER BAR
    # =========================================================================
    def _build_topbar(self):
        self.topbar = ctk.CTkFrame(self, height=64, corner_radius=0)
        self.topbar.grid(row=0, column=1, sticky="ew")
        self.topbar.grid_columnconfigure(0, weight=1)

        # Active Page Title
        self.page_title_label = ctk.CTkLabel(
            self.topbar,
            text="Dashboard Overview",
            font=FONTS["title"],
            anchor="w"
        )
        self.page_title_label.grid(row=0, column=0, sticky="w", padx=24, pady=14)

        # Right Controls: Theme Toggle + User Profile + Logout
        right_frame = ctk.CTkFrame(self.topbar, fg_color="transparent")
        right_frame.grid(row=0, column=1, sticky="e", padx=20, pady=14)

        # Theme Switcher Button
        theme_icon = "☀️ Light" if self.current_theme == "dark" else "🌙 Dark"
        self.theme_btn = ctk.CTkButton(
            right_frame,
            text=theme_icon,
            width=90,
            height=34,
            font=FONTS["caption"],
            fg_color=("#E5E7EB", "#1F2937"),
            text_color=("gray20", "gray90"),
            hover_color=("#D1D5DB", "#374151"),
            command=self.toggle_theme
        )
        self.theme_btn.pack(side="left", padx=(0, 14))

        # User Pill with Role Badge
        user_name = self.current_user.full_name if self.current_user else "User"
        role_name = self.current_user.role_name if self.current_user else "Attendant"
        badge_color = "#3B82F6" if role_name.lower() == "admin" else "#10B981"

        user_pill = ctk.CTkFrame(right_frame, corner_radius=8, fg_color=("#E5E7EB", "#1F2937"))
        user_pill.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(
            user_pill,
            text=f"👤 {user_name}",
            font=FONTS["body_bold"]
        ).pack(side="left", padx=(10, 6), pady=6)

        ctk.CTkLabel(
            user_pill,
            text=f" {role_name.upper()} ",
            font=FONTS["badge"],
            fg_color=badge_color,
            text_color="#FFFFFF",
            corner_radius=4
        ).pack(side="left", padx=(0, 8), pady=6)

        # Logout Button
        logout_btn = ctk.CTkButton(
            right_frame,
            text="Logout",
            width=80,
            height=34,
            font=FONTS["body_bold"],
            fg_color="#EF4444",
            hover_color="#DC2626",
            command=self._handle_logout
        )
        logout_btn.pack(side="left")

    # =========================================================================
    # CONTENT CONTAINER
    # =========================================================================
    def _build_content_area(self):
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.grid(row=1, column=1, sticky="nsew", padx=20, pady=16)
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

    def register_view(self, key: str, view_instance):
        """Registers a view frame into the content switcher."""
        self.views[key] = view_instance
        view_instance.grid(row=0, column=0, sticky="nsew")
        view_instance.grid_remove()  # Initially hidden

    def navigate_to(self, key: str):
        """Switches visible view in content container and updates sidebar styling."""
        if key not in self.views:
            return

        # Hide current
        if self.active_view_name and self.active_view_name in self.views:
            self.views[self.active_view_name].grid_remove()

        # Update button styles
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(
                    fg_color=("#3B82F6", "#2563EB"),
                    text_color="#FFFFFF"
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=("#111827", "#E5E7EB")
                )

        # Show target view
        target_view = self.views[key]
        target_view.grid()
        self.active_view_name = key

        # Call refresh hook if target view defines one
        if hasattr(target_view, "refresh"):
            target_view.refresh()

        # Update topbar title
        titles = {
            "dashboard": "Dashboard Overview",
            "entry": "Vehicle Entry Registration",
            "exit": "Vehicle Exit & Automated Billing",
            "slots": "Dynamic Slot Management & Pricing",
            "records": "Parking Records & History",
            "employees": "Employee Account Management",
            "bug_tracker": "Q09 Bug Tracker & Quality Assurance",
            "reports": "Analytical Reports & Export",
        }
        self.page_title_label.configure(text=titles.get(key, "ParkSmart"))

    def toggle_theme(self):
        """Toggles between Dark Mode and Light Mode and persists setting in SQLite."""
        new_theme = "light" if self.current_theme == "dark" else "dark"
        self.current_theme = new_theme
        ctk.set_appearance_mode(new_theme)
        
        # Save to database
        self.settings_repo.set("theme", new_theme, "User preferred interface theme")
        self.conn.commit()

        # Update button text
        self.theme_btn.configure(text="☀️ Light" if new_theme == "dark" else "🌙 Dark")

        # Notify active view to redraw canvas or theme-dependent components
        if self.active_view_name and self.active_view_name in self.views:
            active_view = self.views[self.active_view_name]
            if hasattr(active_view, "on_theme_changed"):
                active_view.on_theme_changed()

    def _handle_logout(self):
        """Logs out and invokes parent callback to display login window."""
        self.auth_service.logout()
        self.destroy()
        self.on_logout_callback()

