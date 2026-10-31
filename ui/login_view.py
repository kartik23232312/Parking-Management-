"""
ParkSmart — Modern Login & First-Run Setup View
===============================================
Presents a modern card interface for authentication and the first-run
initial Administrator setup wizard. Supports immediate Dark/Light theme switching.
"""

import customtkinter as ctk
from config.settings import APP_NAME, APP_SUBTITLE, QUALITY_GOAL
from config.theme import FONTS
from services.auth_service import AuthService
from utils.exceptions import AuthenticationError, ValidationError, ParkSmartError


class LoginView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, on_login_success, on_theme_toggle=None):
        super().__init__(master, fg_color="transparent")
        self.auth_service = auth_service
        self.on_login_success = on_login_success
        self.on_theme_toggle = on_theme_toggle

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Center card container
        self.card = ctk.CTkFrame(self, width=440, corner_radius=16)
        self.card.grid(row=0, column=0, padx=20, pady=20)
        self.card.grid_columnconfigure(0, weight=1)

        # Build view based on setup state
        if self.auth_service.is_first_run():
            self._build_first_run_setup()
        else:
            self._build_login_form()

    # =========================================================================
    # NORMAL LOGIN FORM
    # =========================================================================
    def _build_login_form(self):
        # App Header
        icon_label = ctk.CTkLabel(self.card, text="🅿️", font=("Segoe UI Emoji", 42))
        icon_label.grid(row=0, column=0, pady=(32, 4))

        title = ctk.CTkLabel(self.card, text=APP_NAME, font=FONTS["title"])
        title.grid(row=1, column=0, pady=(0, 2))

        subtitle = ctk.CTkLabel(
            self.card,
            text=f"{APP_SUBTITLE} • {QUALITY_GOAL}",
            font=FONTS["caption"],
            text_color=("gray60", "gray70")
        )
        subtitle.grid(row=2, column=0, pady=(0, 24))

        # Inputs Frame
        form_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        form_frame.grid(row=3, column=0, sticky="ew", padx=36)
        form_frame.grid_columnconfigure(0, weight=1)

        # Username
        ctk.CTkLabel(form_frame, text="Username", font=FONTS["body_bold"], anchor="w").grid(
            row=0, column=0, sticky="w", pady=(4, 2)
        )
        self.username_entry = ctk.CTkEntry(
            form_frame, height=40, font=FONTS["body"],
            placeholder_text="Enter your username"
        )
        self.username_entry.grid(row=1, column=0, sticky="ew", pady=(0, 14))

        # Password
        ctk.CTkLabel(form_frame, text="Password", font=FONTS["body_bold"], anchor="w").grid(
            row=2, column=0, sticky="w", pady=(4, 2)
        )
        self.password_entry = ctk.CTkEntry(
            form_frame, height=40, font=FONTS["body"],
            placeholder_text="Enter your password", show="•"
        )
        self.password_entry.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        # Error label for user feedback
        self.error_label = ctk.CTkLabel(
            form_frame, text="", font=FONTS["caption"],
            text_color="#EF4444", wraplength=340
        )
        self.error_label.grid(row=4, column=0, sticky="w", pady=(0, 12))

        # Login Button
        self.login_btn = ctk.CTkButton(
            form_frame,
            text="Sign In",
            height=42,
            font=FONTS["body_bold"],
            command=self._handle_login
        )
        self.login_btn.grid(row=5, column=0, sticky="ew", pady=(0, 28))

        # Bind Enter key
        self.username_entry.bind("<Return>", lambda e: self.password_entry.focus())
        self.password_entry.bind("<Return>", lambda e: self._handle_login())
        self.username_entry.focus()

    def _handle_login(self):
        self.error_label.configure(text="")
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        try:
            user = self.auth_service.login(username, password)
            self.on_login_success(user)
        except (AuthenticationError, ValidationError, ParkSmartError) as e:
            self.error_label.configure(text=str(e))
        except Exception as e:
            self.error_label.configure(text=f"An unexpected error occurred: {str(e)}")

    # =========================================================================
    # FIRST RUN ADMINISTRATOR SETUP WIZARD
    # =========================================================================
    def _build_first_run_setup(self):
        icon_label = ctk.CTkLabel(self.card, text="🛡️", font=("Segoe UI Emoji", 40))
        icon_label.grid(row=0, column=0, pady=(28, 4))

        title = ctk.CTkLabel(self.card, text="Initial System Setup", font=FONTS["title"])
        title.grid(row=1, column=0, pady=(0, 2))

        subtitle = ctk.CTkLabel(
            self.card,
            text="Create the primary Administrator account to secure the system.",
            font=FONTS["caption"],
            text_color=("gray60", "gray70"),
            wraplength=360
        )
        subtitle.grid(row=2, column=0, pady=(0, 18))

        # Form
        form_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        form_frame.grid(row=3, column=0, sticky="ew", padx=36)
        form_frame.grid_columnconfigure(0, weight=1)

        # Full Name
        ctk.CTkLabel(form_frame, text="Full Name", font=FONTS["body_bold"], anchor="w").grid(
            row=0, column=0, sticky="w", pady=(2, 2)
        )
        self.setup_name_entry = ctk.CTkEntry(
            form_frame, height=38, font=FONTS["body"],
            placeholder_text="e.g. Chief Admin"
        )
        self.setup_name_entry.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        # Username
        ctk.CTkLabel(form_frame, text="Administrator Username", font=FONTS["body_bold"], anchor="w").grid(
            row=2, column=0, sticky="w", pady=(2, 2)
        )
        self.setup_user_entry = ctk.CTkEntry(
            form_frame, height=38, font=FONTS["body"],
            placeholder_text="e.g. admin"
        )
        self.setup_user_entry.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        # Password
        ctk.CTkLabel(form_frame, text="Password (min 6 chars, letters & digits)", font=FONTS["body_bold"], anchor="w").grid(
            row=4, column=0, sticky="w", pady=(2, 2)
        )
        self.setup_pwd_entry = ctk.CTkEntry(
            form_frame, height=38, font=FONTS["body"],
            placeholder_text="Create a strong password", show="•"
        )
        self.setup_pwd_entry.grid(row=5, column=0, sticky="ew", pady=(0, 10))

        # Confirm Password
        ctk.CTkLabel(form_frame, text="Confirm Password", font=FONTS["body_bold"], anchor="w").grid(
            row=6, column=0, sticky="w", pady=(2, 2)
        )
        self.setup_confirm_entry = ctk.CTkEntry(
            form_frame, height=38, font=FONTS["body"],
            placeholder_text="Re-enter password", show="•"
        )
        self.setup_confirm_entry.grid(row=7, column=0, sticky="ew", pady=(0, 10))

        # Error label
        self.setup_error_label = ctk.CTkLabel(
            form_frame, text="", font=FONTS["caption"],
            text_color="#EF4444", wraplength=340
        )
        self.setup_error_label.grid(row=8, column=0, sticky="w", pady=(0, 10))

        # Submit button
        self.setup_btn = ctk.CTkButton(
            form_frame,
            text="Create Administrator & Launch",
            height=42,
            font=FONTS["body_bold"],
            fg_color="#10B981",
            hover_color="#059669",
            command=self._handle_setup_submit
        )
        self.setup_btn.grid(row=9, column=0, sticky="ew", pady=(0, 24))

        self.setup_name_entry.focus()

    def _handle_setup_submit(self):
        self.setup_error_label.configure(text="")
        name = self.setup_name_entry.get().strip()
        user = self.setup_user_entry.get().strip()
        pwd = self.setup_pwd_entry.get()
        confirm = self.setup_confirm_entry.get()

        if pwd != confirm:
            self.setup_error_label.configure(text="Passwords do not match.")
            return

        try:
            # Create initial admin
            admin_user = self.auth_service.setup_initial_admin(user, pwd, name)
            # Log in automatically
            logged_in = self.auth_service.login(user, pwd)
            self.on_login_success(logged_in)
        except (ValidationError, ParkSmartError) as e:
            self.setup_error_label.configure(text=str(e))
        except Exception as e:
            self.setup_error_label.configure(text=f"Setup failed: {str(e)}")

