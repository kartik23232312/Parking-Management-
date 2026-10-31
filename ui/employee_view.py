"""
ParkSmart — Employee Account Management View
============================================
Admin interface for provisioning attendant accounts, viewing productivity statistics,
resetting credentials, and toggling active/inactive status.
"""

import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from config.theme import FONTS, THEMES
from services.employee_service import EmployeeService
from services.auth_service import AuthService
from database.connection import get_connection
from utils.exceptions import ValidationError, ParkSmartError
from ui.components.toast import Toast


class EmployeeView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.conn = get_connection()
        self.employee_service = EmployeeService(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_toolbar()
        self._build_table_container()
        self.refresh()

    def _build_toolbar(self):
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        toolbar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(toolbar, text="👥  Employee Accounts & Permissions", font=FONTS["title"]).pack(side="left")

        add_btn = ctk.CTkButton(
            toolbar,
            text="➕  Add New Employee",
            font=FONTS["body_bold"],
            height=36,
            fg_color="#10B981",
            hover_color="#059669",
            command=self._open_create_dialog
        )
        add_btn.pack(side="right")

    def _build_table_container(self):
        self.scroll_frame = ctk.CTkScrollableFrame(self, corner_radius=12)
        self.scroll_frame.grid(row=1, column=0, sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)

    def refresh(self):
        for w in self.scroll_frame.winfo_children():
            w.destroy()

        employees = self.employee_service.list_employees_with_stats()

        headers = ["ID", "Username", "Full Name", "Role", "Status", "Entries", "Exits", "Actions"]
        col_widths = [45, 120, 150, 95, 90, 75, 75, 180]

        hdr_frame = ctk.CTkFrame(self.scroll_frame, height=36, corner_radius=6, fg_color=("#E5E7EB", "#111827"))
        hdr_frame.pack(fill="x", pady=(0, 4))
        for idx, (title, w) in enumerate(zip(headers, col_widths)):
            lbl = ctk.CTkLabel(hdr_frame, text=title, font=FONTS["caption"], width=w, anchor="w" if idx > 0 else "center")
            lbl.pack(side="left", padx=4, pady=6)

        mode = ctk.get_appearance_mode().lower()
        row_even = THEMES[mode]["table_row_even"]
        row_odd = THEMES[mode]["table_row_odd"]

        for idx, emp in enumerate(employees):
            bg = row_even if idx % 2 == 0 else row_odd
            row = ctk.CTkFrame(self.scroll_frame, height=40, corner_radius=4, fg_color=bg)
            row.pack(fill="x", pady=2)

            is_active = bool(emp["is_active"])
            status_text = "🟢 Active" if is_active else "🔴 Inactive"
            role_badge_color = "#3B82F6" if emp["role_name"].lower() == "admin" else "#10B981"

            # ID
            ctk.CTkLabel(row, text=str(emp["user_id"]), font=FONTS["caption"], width=col_widths[0], anchor="center").pack(side="left", padx=4)
            # Username
            ctk.CTkLabel(row, text=emp["username"], font=FONTS["body_bold"], width=col_widths[1], anchor="w").pack(side="left", padx=4)
            # Full Name
            ctk.CTkLabel(row, text=emp["full_name"], font=FONTS["caption"], width=col_widths[2], anchor="w").pack(side="left", padx=4)

            # Role Badge
            role_box = ctk.CTkFrame(row, width=col_widths[3], fg_color="transparent")
            role_box.pack(side="left", padx=4)
            ctk.CTkLabel(
                role_box, text=f" {emp['role_name']} ", font=FONTS["badge"],
                fg_color=role_badge_color, text_color="#FFFFFF", corner_radius=4
            ).pack(side="left")

            # Status
            ctk.CTkLabel(row, text=status_text, font=FONTS["caption"], width=col_widths[4], anchor="w").pack(side="left", padx=4)
            # Entries
            ctk.CTkLabel(row, text=str(emp["entries_count"]), font=FONTS["body_bold"], width=col_widths[5], anchor="w").pack(side="left", padx=4)
            # Exits
            ctk.CTkLabel(row, text=str(emp["exits_count"]), font=FONTS["body_bold"], width=col_widths[6], anchor="w").pack(side="left", padx=4)

            # Action Buttons
            action_box = ctk.CTkFrame(row, width=col_widths[7], fg_color="transparent")
            action_box.pack(side="left", padx=4)

            reset_btn = ctk.CTkButton(
                action_box, text="Reset Pwd", font=FONTS["caption"], width=74, height=26,
                command=lambda e=emp: self._open_reset_dialog(e)
            )
            reset_btn.pack(side="left", padx=(0, 4))

            toggle_label = "Deactivate" if is_active else "Activate"
            toggle_color = "#EF4444" if is_active else "#10B981"
            toggle_hover = "#DC2626" if is_active else "#059669"

            toggle_btn = ctk.CTkButton(
                action_box, text=toggle_label, font=FONTS["caption"], width=78, height=26,
                fg_color=toggle_color, hover_color=toggle_hover,
                command=lambda e=emp, act=(not is_active): self._toggle_status(e, act)
            )
            toggle_btn.pack(side="left")

    def _open_create_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Add New Employee")
        dialog.geometry("400x440")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="New Employee Account", font=FONTS["title"]).pack(pady=(20, 14))

        ctk.CTkLabel(dialog, text="Full Name", font=FONTS["body_bold"], anchor="w").pack(padx=32, anchor="w")
        name_entry = ctk.CTkEntry(dialog, width=336, placeholder_text="e.g. John Doe")
        name_entry.pack(pady=(2, 10))

        ctk.CTkLabel(dialog, text="Username", font=FONTS["body_bold"], anchor="w").pack(padx=32, anchor="w")
        user_entry = ctk.CTkEntry(dialog, width=336, placeholder_text="e.g. jdoe_attendant")
        user_entry.pack(pady=(2, 10))

        ctk.CTkLabel(dialog, text="Role", font=FONTS["body_bold"], anchor="w").pack(padx=32, anchor="w")
        role_combo = ctk.CTkComboBox(dialog, values=["Attendant", "Admin"], width=336)
        role_combo.set("Attendant")
        role_combo.pack(pady=(2, 10))

        ctk.CTkLabel(dialog, text="Password (min 6 chars, letters & digits)", font=FONTS["body_bold"], anchor="w").pack(padx=32, anchor="w")
        pwd_entry = ctk.CTkEntry(dialog, width=336, show="•", placeholder_text="Password")
        pwd_entry.pack(pady=(2, 12))

        err_lbl = ctk.CTkLabel(dialog, text="", text_color="#EF4444", font=FONTS["caption"], wraplength=330)
        err_lbl.pack(pady=(0, 8))

        def create():
            err_lbl.configure(text="")
            try:
                current_user = self.auth_service.session.current_user
                self.employee_service.create_employee(
                    username=user_entry.get().strip(),
                    password=pwd_entry.get(),
                    full_name=name_entry.get().strip(),
                    role_name=role_combo.get(),
                    admin_user_id=current_user.user_id if current_user else 1,
                    admin_username=current_user.username if current_user else "Admin"
                )
                dialog.destroy()
                self.refresh()
                Toast(self, "Employee account created successfully!", level="success").pack(pady=4)
            except (ValidationError, ParkSmartError) as e:
                err_lbl.configure(text=str(e))
            except Exception as e:
                err_lbl.configure(text=f"Error: {str(e)}")

        ctk.CTkButton(
            dialog, text="Create Account", font=FONTS["body_bold"],
            height=40, width=336, fg_color="#10B981", hover_color="#059669",
            command=create
        ).pack(pady=(0, 20))

    def _open_reset_dialog(self, emp):
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Reset Password: {emp['username']}")
        dialog.geometry("380x280")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(dialog, text=f"Reset Password for '{emp['username']}'", font=FONTS["section"]).pack(pady=(20, 12))

        ctk.CTkLabel(dialog, text="New Password", font=FONTS["body_bold"], anchor="w").pack(padx=32, anchor="w")
        new_pwd = ctk.CTkEntry(dialog, width=316, show="•")
        new_pwd.pack(pady=(4, 12))

        err_lbl = ctk.CTkLabel(dialog, text="", text_color="#EF4444", font=FONTS["caption"])
        err_lbl.pack(pady=(0, 8))

        def reset():
            err_lbl.configure(text="")
            try:
                current_user = self.auth_service.session.current_user
                self.employee_service.reset_password(
                    user_id=emp["user_id"],
                    new_password=new_pwd.get(),
                    admin_user_id=current_user.user_id if current_user else 1,
                    admin_username=current_user.username if current_user else "Admin"
                )
                dialog.destroy()
                Toast(self, f"Password reset for {emp['username']} successfully!", level="success").pack(pady=4)
            except (ValidationError, ParkSmartError) as e:
                err_lbl.configure(text=str(e))
            except Exception as e:
                err_lbl.configure(text=f"Error: {str(e)}")

        ctk.CTkButton(
            dialog, text="Update Password", font=FONTS["body_bold"],
            height=38, width=316, command=reset
        ).pack(pady=(0, 16))

    def _toggle_status(self, emp, new_active):
        try:
            current_user = self.auth_service.session.current_user
            self.employee_service.toggle_status(
                user_id=emp["user_id"],
                is_active=new_active,
                admin_user_id=current_user.user_id if current_user else 1,
                admin_username=current_user.username if current_user else "Admin"
            )
            self.refresh()
            status_word = "activated" if new_active else "deactivated"
            Toast(self, f"Account {emp['username']} {status_word}.", level="info").pack(pady=4)
        except (ValidationError, ParkSmartError) as e:
            Toast(self, str(e), level="error").pack(pady=4)
        except Exception as e:
            Toast(self, f"Action failed: {str(e)}", level="error").pack(pady=4)

