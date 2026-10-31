"""
ParkSmart — TQM Q09 Dedicated Bug Tracker View
==============================================
Defect capture, status lifecycle progression, Pareto classification,
and quality audit logging for Total Quality Management Goal Q09 (Reduce Bugs).
"""

import os
from tkinter import filedialog
import customtkinter as ctk
from config.theme import FONTS, THEMES
from services.bug_service import BugService
from services.auth_service import AuthService
from database.connection import get_connection
from utils.exceptions import ValidationError, ParkSmartError
from ui.components.toast import Toast
from ui.components.stat_card import StatCard


class BugTrackerView(ctk.CTkFrame):
    def __init__(self, master, auth_service: AuthService, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.conn = get_connection()
        self.bug_service = BugService(self.conn)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_kpi_bar()
        self._build_toolbar()
        self._build_bugs_list()
        self.refresh()

    # =========================================================================
    # ROW 0: DEFECT METRIC KPI TILES
    # =========================================================================
    def _build_kpi_bar(self):
        kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        kpi_frame.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        for i in range(4):
            kpi_frame.grid_columnconfigure(i, weight=1)

        self.kpi_total = StatCard(kpi_frame, title="Total Defects", value="0", icon="🐛", badge_text="TRACKED")
        self.kpi_total.grid(row=0, column=0, padx=6, sticky="ew")

        self.kpi_open = StatCard(kpi_frame, title="Active / Open", value="0", icon="⚠️", badge_text="OPEN", badge_color="#F59E0B")
        self.kpi_open.grid(row=0, column=1, padx=6, sticky="ew")

        self.kpi_resolved = StatCard(kpi_frame, title="Resolved Defects", value="0", icon="✅", badge_text="FIXED", badge_color="#10B981")
        self.kpi_resolved.grid(row=0, column=2, padx=6, sticky="ew")

        self.kpi_critical = StatCard(kpi_frame, title="Critical / High", value="0", icon="🔥", badge_text="HIGH RISK", badge_color="#EF4444")
        self.kpi_critical.grid(row=0, column=3, padx=6, sticky="ew")

    # =========================================================================
    # ROW 1: TOOLBAR & FILTERS
    # =========================================================================
    def _build_toolbar(self):
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        toolbar.grid_columnconfigure(0, weight=1)

        # Filters left
        left = ctk.CTkFrame(toolbar, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(left, text="Status:", font=FONTS["body_bold"]).pack(side="left", padx=(0, 6))
        self.status_filter = ctk.CTkComboBox(
            left,
            values=["All", "Open", "In Progress", "Resolved", "Closed", "Reopened"],
            width=120,
            command=lambda v: self.render_bugs()
        )
        self.status_filter.set("All")
        self.status_filter.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(left, text="Severity:", font=FONTS["body_bold"]).pack(side="left", padx=(0, 6))
        self.severity_filter = ctk.CTkComboBox(
            left,
            values=["All", "Critical", "High", "Medium", "Low"],
            width=120,
            command=lambda v: self.render_bugs()
        )
        self.severity_filter.set("All")
        self.severity_filter.pack(side="left")

        # Actions right
        right = ctk.CTkFrame(toolbar, fg_color="transparent")
        right.grid(row=0, column=1, sticky="e")

        export_btn = ctk.CTkButton(
            right,
            text="📥 Export CSV",
            font=FONTS["body_bold"],
            width=110,
            fg_color=("#E5E7EB", "#374151"),
            text_color=("gray20", "gray90"),
            hover_color=("#D1D5DB", "#4B5563"),
            command=self._handle_export_csv
        )
        export_btn.pack(side="left", padx=(0, 10))

        report_btn = ctk.CTkButton(
            right,
            text="🐛  Log New Defect",
            font=FONTS["body_bold"],
            height=36,
            fg_color="#EF4444",
            hover_color="#DC2626",
            command=self._open_new_bug_dialog
        )
        report_btn.pack(side="left")

    # =========================================================================
    # ROW 2: BUGS LIST CONTAINER
    # =========================================================================
    def _build_bugs_list(self):
        self.scroll_frame = ctk.CTkScrollableFrame(self, corner_radius=12)
        self.scroll_frame.grid(row=2, column=0, sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)

    def refresh(self):
        stats = self.bug_service.get_statistics()
        self.kpi_total.update_value(str(stats["total"]))
        self.kpi_open.update_value(str(stats["open"]))
        self.kpi_resolved.update_value(str(stats["resolved"]))

        crit_count = stats["by_severity"].get("Critical", 0) + stats["by_severity"].get("High", 0)
        self.kpi_critical.update_value(str(crit_count))

        self.bugs = self.bug_service.list_bugs()
        self.render_bugs()

    def render_bugs(self):
        for w in self.scroll_frame.winfo_children():
            w.destroy()

        s_filter = self.status_filter.get()
        v_filter = self.severity_filter.get()

        filtered = []
        for b in self.bugs:
            if s_filter != "All" and b.status != s_filter:
                continue
            if v_filter != "All" and b.severity != v_filter:
                continue
            filtered.append(b)

        if not filtered:
            ctk.CTkLabel(
                self.scroll_frame,
                text="No defect records found matching current criteria.",
                font=FONTS["body"],
                text_color=("gray60", "gray70")
            ).pack(pady=40)
            return

        sev_colors = {
            "Critical": "#EF4444",
            "High": "#F59E0B",
            "Medium": "#3B82F6",
            "Low": "#6B7280"
        }
        status_colors = {
            "Open": "#EF4444",
            "In Progress": "#3B82F6",
            "Resolved": "#10B981",
            "Closed": "#6B7280",
            "Reopened": "#F59E0B"
        }

        mode = ctk.get_appearance_mode().lower()
        row_bg = THEMES[mode]["bg_card"]

        for b in filtered:
            card = ctk.CTkFrame(self.scroll_frame, corner_radius=10, fg_color=row_bg)
            card.pack(fill="x", pady=4, padx=4)
            card.grid_columnconfigure(1, weight=1)

            # Left: Bug ID
            ctk.CTkLabel(card, text=b.bug_id, font=FONTS["body_bold"], width=75, text_color="#3B82F6").grid(
                row=0, column=0, rowspan=2, padx=12, pady=10
            )

            # Center: Title & Metadata
            ctk.CTkLabel(card, text=b.title, font=FONTS["body_bold"], anchor="w").grid(
                row=0, column=1, sticky="w", pady=(8, 2)
            )
            ctk.CTkLabel(
                card,
                text=f"Reported by {b.reporter_username or 'User'} • {b.reported_at[:16]}   |   Priority: {b.priority}",
                font=FONTS["caption"],
                text_color=("gray60", "gray70"),
                anchor="w"
            ).grid(row=1, column=1, sticky="w", pady=(0, 8))

            # Right: Severity & Status Badges + Action
            right_box = ctk.CTkFrame(card, fg_color="transparent")
            right_box.grid(row=0, column=2, rowspan=2, padx=14, pady=10, sticky="e")

            # Severity badge
            ctk.CTkLabel(
                right_box,
                text=f" {b.severity.upper()} ",
                font=FONTS["badge"],
                fg_color=sev_colors.get(b.severity, "#6B7280"),
                text_color="#FFFFFF",
                corner_radius=4
            ).pack(side="left", padx=4)

            # Status badge
            ctk.CTkLabel(
                right_box,
                text=f" {b.status.upper()} ",
                font=FONTS["badge"],
                fg_color=status_colors.get(b.status, "#6B7280"),
                text_color="#FFFFFF",
                corner_radius=4
            ).pack(side="left", padx=4)

            # View/Manage button
            ctk.CTkButton(
                right_box,
                text="Details →",
                font=FONTS["caption"],
                width=72,
                height=26,
                command=lambda bug=b: self._open_bug_details_dialog(bug)
            ).pack(side="left", padx=(6, 0))

    # =========================================================================
    # DIALOG: LOG NEW DEFECT
    # =========================================================================
    def _open_new_bug_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Report New Software Defect (TQM Q09)")
        dialog.geometry("520x620")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Log Defect (TQM Q09)", font=FONTS["title"]).pack(pady=(16, 4))
        ctk.CTkLabel(
            dialog,
            text="Capture complete reproduction steps and observed vs expected results.",
            font=FONTS["caption"],
            text_color=("gray60", "gray70")
        ).pack(pady=(0, 12))

        scroll = ctk.CTkScrollableFrame(dialog, height=440)
        scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        # Title
        ctk.CTkLabel(scroll, text="Defect Title *", font=FONTS["body_bold"], anchor="w").pack(fill="x", pady=(2, 2))
        title_entry = ctk.CTkEntry(scroll, placeholder_text="e.g. Receipt calculation rounding issue on short duration")
        title_entry.pack(fill="x", pady=(0, 8))

        # Severity & Priority
        row_opts = ctk.CTkFrame(scroll, fg_color="transparent")
        row_opts.pack(fill="x", pady=(0, 8))
        row_opts.grid_columnconfigure(0, weight=1)
        row_opts.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(row_opts, text="Severity *", font=FONTS["body_bold"], anchor="w").grid(row=0, column=0, sticky="w")
        sev_combo = ctk.CTkComboBox(row_opts, values=["Low", "Medium", "High", "Critical"])
        sev_combo.set("Medium")
        sev_combo.grid(row=1, column=0, sticky="ew", padx=(0, 6))

        ctk.CTkLabel(row_opts, text="Priority *", font=FONTS["body_bold"], anchor="w").grid(row=0, column=1, sticky="w")
        pri_combo = ctk.CTkComboBox(row_opts, values=["Low", "Medium", "High", "Urgent"])
        pri_combo.set("Medium")
        pri_combo.grid(row=1, column=1, sticky="ew", padx=(6, 0))

        # Description
        ctk.CTkLabel(scroll, text="Detailed Description *", font=FONTS["body_bold"], anchor="w").pack(fill="x", pady=(2, 2))
        desc_tb = ctk.CTkTextbox(scroll, height=70)
        desc_tb.pack(fill="x", pady=(0, 8))

        # Steps to reproduce
        ctk.CTkLabel(scroll, text="Steps to Reproduce", font=FONTS["body_bold"], anchor="w").pack(fill="x", pady=(2, 2))
        steps_tb = ctk.CTkTextbox(scroll, height=60)
        steps_tb.pack(fill="x", pady=(0, 8))

        # Expected vs Actual
        ctk.CTkLabel(scroll, text="Expected Result", font=FONTS["body_bold"], anchor="w").pack(fill="x", pady=(2, 2))
        expected_entry = ctk.CTkEntry(scroll, placeholder_text="e.g. Total fee should show exactly ₹30.00")
        expected_entry.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(scroll, text="Actual Result", font=FONTS["body_bold"], anchor="w").pack(fill="x", pady=(2, 2))
        actual_entry = ctk.CTkEntry(scroll, placeholder_text="e.g. Showed float rounding error ₹30.00000004")
        actual_entry.pack(fill="x", pady=(0, 8))

        err_lbl = ctk.CTkLabel(dialog, text="", text_color="#EF4444", font=FONTS["caption"])
        err_lbl.pack(pady=(0, 6))

        def submit_bug():
            err_lbl.configure(text="")
            t = title_entry.get().strip()
            d = desc_tb.get("1.0", "end").strip()
            s = steps_tb.get("1.0", "end").strip()
            exp = expected_entry.get().strip()
            act = actual_entry.get().strip()
            sev = sev_combo.get()
            pri = pri_combo.get()

            user = self.auth_service.session.current_user
            user_id = user.user_id if user else 1
            username = user.username if user else "Reporter"

            try:
                bug = self.bug_service.create_bug(
                    title=t,
                    description=d,
                    severity=sev,
                    priority=pri,
                    reported_by_user_id=user_id,
                    reporter_username=username,
                    steps_to_reproduce=s,
                    expected_result=exp,
                    actual_result=act
                )
                dialog.destroy()
                self.refresh()
                Toast(self, f"Defect '{bug.bug_id}' logged into TQM repository.", level="success").pack(pady=4)
            except (ValidationError, ParkSmartError) as e:
                err_lbl.configure(text=str(e))
            except Exception as e:
                err_lbl.configure(text=f"Failed: {str(e)}")

        ctk.CTkButton(
            dialog, text="Submit Defect to Tracker", font=FONTS["body_bold"],
            height=40, fg_color="#EF4444", hover_color="#DC2626", command=submit_bug
        ).pack(fill="x", padx=20, pady=(0, 16))

    # =========================================================================
    # DIALOG: BUG DETAILS & STATUS LIFECYCLE
    # =========================================================================
    def _open_bug_details_dialog(self, bug):
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Defect Details: {bug.bug_id}")
        dialog.geometry("540x560")
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(dialog, text=f"{bug.bug_id} — {bug.title}", font=FONTS["title"], wraplength=500).pack(pady=(16, 4))
        ctk.CTkLabel(
            dialog,
            text=f"Reported on {bug.reported_at} by {bug.reporter_username or 'User'}",
            font=FONTS["caption"],
            text_color=("gray60", "gray70")
        ).pack(pady=(0, 10))

        content_box = ctk.CTkScrollableFrame(dialog, height=340)
        content_box.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        items = [
            ("Severity", bug.severity),
            ("Priority", bug.priority),
            ("Current Status", bug.status),
            ("Description", bug.description),
            ("Steps to Reproduce", bug.steps_to_reproduce or "None provided"),
            ("Expected Result", bug.expected_result or "None provided"),
            ("Actual Result", bug.actual_result or "None provided"),
            ("Resolution Notes", bug.resolution_notes or "Pending resolution"),
        ]
        for title, val in items:
            ctk.CTkLabel(content_box, text=title, font=FONTS["body_bold"], anchor="w").pack(fill="x", pady=(4, 1))
            ctk.CTkLabel(
                content_box,
                text=str(val),
                font=FONTS["caption"],
                text_color=("gray70", "gray80"),
                anchor="w",
                justify="left",
                wraplength=470
            ).pack(fill="x", pady=(0, 6))

        # Bottom Lifecycle Update
        status_bar = ctk.CTkFrame(dialog, fg_color="transparent")
        status_bar.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkLabel(status_bar, text="Update Status:", font=FONTS["body_bold"]).pack(side="left", padx=(0, 6))
        new_status_combo = ctk.CTkComboBox(status_bar, values=["Open", "In Progress", "Resolved", "Closed", "Reopened"], width=130)
        new_status_combo.set(bug.status)
        new_status_combo.pack(side="left", padx=(0, 8))

        res_entry = ctk.CTkEntry(status_bar, placeholder_text="Add resolution notes...", width=200)
        res_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def update_bug():
            ns = new_status_combo.get()
            notes = res_entry.get().strip() or bug.resolution_notes
            user = self.auth_service.session.current_user
            user_id = user.user_id if user else 1
            username = user.username if user else "Admin"

            try:
                self.bug_service.update_status(
                    bug_id=bug.bug_id,
                    new_status=ns,
                    user_id=user_id,
                    username=username,
                    resolution_notes=notes
                )
                dialog.destroy()
                self.refresh()
                Toast(self, f"Defect {bug.bug_id} updated to '{ns}'.", level="info").pack(pady=4)
            except Exception as e:
                messagebox.showerror("Update Error", str(e))

        ctk.CTkButton(status_bar, text="Update", font=FONTS["body_bold"], width=80, command=update_bug).pack(side="right")

    def _handle_export_csv(self):
        try:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Save TQM Defect Report CSV"
            )
            if not file_path:
                return

            saved_path = self.bug_service.export_bugs_to_csv(filepath=file_path)
            Toast(self, f"Defects exported successfully to {os.path.basename(saved_path)}", level="success").pack(pady=4)
        except Exception as e:
            Toast(self, f"Export failed: {str(e)}", level="error").pack(pady=4)

