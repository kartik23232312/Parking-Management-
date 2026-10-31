"""
ParkSmart — Smart Parking Management System
==========================================
Main Application Bootstrap & Lifecycle Manager
TQM Quality Goal: Q09 — Reduce Bugs (BBAT104)

Authors: ParkSmart Engineering Team
Compatible with Windows 10 & Windows 11
"""

import sys
import os
import argparse
import customtkinter as ctk

from config.settings import (
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    QUALITY_GOAL,
    DATABASE_PATH,
    DATA_DIR,
    LOG_DIR
)
from database.connection import get_connection
from database.schema import initialize_database
from database.migrations import apply_migrations
from services.auth_service import AuthService
from ui.login_view import LoginView
from ui.main_window import MainWindow
from ui.dashboard_view import DashboardView
from ui.entry_view import VehicleEntryView
from ui.exit_view import VehicleExitView
from ui.slots_view import SlotsView
from ui.records_view import RecordsView
from ui.employee_view import EmployeeView
from ui.bug_tracker_view import BugTrackerView
from ui.reports_view import ReportsView
from utils.logger import log_info, log_error


class ParkSmartApp:
    def __init__(self):
        log_info("main", "__init__", f"Bootstrapping {APP_NAME} v{APP_VERSION} [{QUALITY_GOAL}]")
        self._init_database()
        self.auth_service = AuthService(conn=self.db_conn)
        self.login_window = None
        self.main_window = None

    def _init_database(self):
        """Initializes database tables, constraints, WAL mode, and migrations."""
        os.makedirs(DATA_DIR, exist_ok=True)
        os.makedirs(LOG_DIR, exist_ok=True)
        self.db_conn = get_connection(DATABASE_PATH)
        initialize_database(self.db_conn)
        apply_migrations(self.db_conn)
        log_info("main", "_init_database", "Database connection established and schema initialized.")

    def run(self):
        """Starts the application lifecycle."""
        self.show_login()

    def show_login(self):
        """Displays the Login or First-Run Setup window."""
        if self.main_window:
            try:
                self.main_window.destroy()
            except Exception:
                pass
            self.main_window = None

        self.login_window = ctk.CTk()
        self.login_window.title(f"{APP_NAME} — Authentication")
        self.login_window.geometry("520x620")
        self.login_window.resizable(False, False)

        # Center login window on screen
        self._center_window(self.login_window, 520, 620)

        login_view = LoginView(
            master=self.login_window,
            auth_service=self.auth_service,
            on_login_success=self.on_login_success
        )
        login_view.pack(fill="both", expand=True)

        self.login_window.mainloop()

    def on_login_success(self, user):
        """Callback triggered after successful authentication."""
        log_info("main", "on_login_success", f"User '{user.username}' successfully authenticated.")
        if self.login_window:
            self.login_window.destroy()
            self.login_window = None

        self.show_main_window()

    def show_main_window(self):
        """Constructs and displays the main dashboard and view container."""
        self.main_window = MainWindow(
            auth_service=self.auth_service,
            on_logout_callback=self.show_login
        )

        # Register views
        dashboard = DashboardView(
            master=self.main_window.content_frame,
            auth_service=self.auth_service,
            on_navigate=self.main_window.navigate_to
        )
        self.main_window.register_view("dashboard", dashboard)

        entry_view = VehicleEntryView(
            master=self.main_window.content_frame,
            auth_service=self.auth_service,
            on_entry_completed=lambda r: self._on_operation_completed()
        )
        self.main_window.register_view("entry", entry_view)

        exit_view = VehicleExitView(
            master=self.main_window.content_frame,
            auth_service=self.auth_service,
            on_exit_completed=lambda r: self._on_operation_completed()
        )
        self.main_window.register_view("exit", exit_view)

        slots_view = SlotsView(
            master=self.main_window.content_frame,
            auth_service=self.auth_service
        )
        self.main_window.register_view("slots", slots_view)

        records_view = RecordsView(
            master=self.main_window.content_frame,
            auth_service=self.auth_service
        )
        self.main_window.register_view("records", records_view)

        # Admin only views
        if self.auth_service.session.is_admin:
            emp_view = EmployeeView(
                master=self.main_window.content_frame,
                auth_service=self.auth_service
            )
            self.main_window.register_view("employees", emp_view)

            reports_view = ReportsView(
                master=self.main_window.content_frame,
                auth_service=self.auth_service
            )
            self.main_window.register_view("reports", reports_view)

        # Bug tracker (Q09)
        bugs_view = BugTrackerView(
            master=self.main_window.content_frame,
            auth_service=self.auth_service
        )
        self.main_window.register_view("bug_tracker", bugs_view)

        # Default navigation
        self.main_window.navigate_to("dashboard")
        self.main_window.mainloop()

    def _on_operation_completed(self):
        """Cross-view refresh hook when entries or checkouts complete."""
        if "dashboard" in self.main_window.views:
            self.main_window.views["dashboard"].refresh()
        if "slots" in self.main_window.views:
            self.main_window.views["slots"].refresh()

    def _center_window(self, win, width: int, height: int):
        """Centers window on the primary screen."""
        win.update_idletasks()
        screen_w = win.winfo_screenwidth()
        screen_h = win.winfo_screenheight()
        x = max(0, int((screen_w - width) / 2))
        y = max(0, int((screen_h - height) / 2))
        win.geometry(f"{width}x{height}+{x}+{y}")


def main():
    parser = argparse.ArgumentParser(description=f"{APP_NAME} — {APP_SUBTITLE}")
    parser.add_argument("--demo", action="store_true", help="Seed realistic demo parking data for evaluation")
    args = parser.parse_args()

    if args.demo:
        from utils.seed_demo import seed_realistic_demo_data
        print("[ParkSmart] Seeding realistic demonstration data...")
        seed_realistic_demo_data()
        print("[ParkSmart] Demo data seeded successfully.")
        return

    app = ParkSmartApp()
    app.run()


if __name__ == "__main__":
    main()
