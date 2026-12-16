"""
ParkSmart — TQM Review 3 & 4 Excel Deliverable Generator
======================================================
Generates the three official BBAT104 TQM Excel (.xlsx) workbooks with live
Excel formulas and verified cached values in docs/tqm_deliverables/:
  1. ParkSmart_Stakeholder_Analysis.xlsx
  2. ParkSmart_FMEA_Analysis.xlsx
  3. ParkSmart_House_of_Quality.xlsx
"""

import os
from pathlib import Path
from scripts.xlsx_builder import SheetSpec, WorkbookBuilder, col_letter

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "docs" / "tqm_deliverables"


# =============================================================================
# 1. STAKEHOLDER EXCEL WORKBOOK
# =============================================================================
def build_stakeholder_workbook(out_path: Path):
    wb = WorkbookBuilder()

    # --- Sheet 1: Stakeholder Register (Each Stakeholder Listed Multiple Times with One VoC Column) ---
    s1 = SheetSpec(name="Stakeholder Register", freeze_row=5)
    s1.set_banner(
        "ParkSmart — Stakeholder Analysis & Multi-VoC Register",
        "Course: BBAT104 (Total Quality Management) | Quality Goal: Q09 — Reduce Bugs | Each Stakeholder Listed Multiple Times with Distinct VoCs",
        12,
    )

    headers = [
        "ID", "Stakeholder Group", "Category", "Role in ParkSmart",
        "Voice of Customer (VoC)", "Influence (1-5)", "Interest (1-5)",
        "Power x Interest", "Engagement Strategy", "Primary Project Modules",
        "Communication Cadence", "Owner",
    ]
    widths = [10, 27, 14, 24, 46, 13, 13, 15, 19, 28, 24, 17]
    s1.row_heights[4] = 32
    for c, (h, w) in enumerate(zip(headers, widths), start=1):
        s1.set(4, c, h, style="header")
        s1.col_widths[c] = w

    stakeholders = [
        # STK-01 Vehicle Drivers / Customers (3 rows with different VoCs & parameters)
        ("STK-01", "Vehicle Drivers / Customers", "External", "End-users parking across floors",
         "I need fair hourly charges based only on vehicle type with zero decimal rounding errors.",
         3, 5, "services/pricing_service.py", "Digital & printed fee breakdown", "Facility Attendant"),
        ("STK-01", "Vehicle Drivers / Customers", "External", "End-users parking across floors",
         "I need a free 15-minute pickup/drop-off grace period and live floor availability before entering.",
         3, 5, "web/static/index.html, app.py", "Home Screen floor availability", "Facility Attendant"),
        ("STK-01", "Vehicle Drivers / Customers", "External", "End-users parking across floors",
         "I need an official itemized receipt that I can print or download directly (PDF / PNG / HTML).",
         3, 5, "web/static/app.js, parking_service", "Printable / PNG / HTML receipt", "Facility Attendant"),

        # STK-02 Parking Attendants / Staff (3 rows)
        ("STK-02", "Parking Attendants / Staff", "Internal", "Frontline gate & billing operators",
         "I need strict RTO/BH registration plate checks and duplicate-entry blocking to prevent gate mistakes.",
         4, 5, "utils/validators.py, parking_service", "Real-time validation toast alerts", "Admin Lead"),
        ("STK-02", "Parking Attendants / Staff", "Internal", "Frontline gate & billing operators",
         "I need a Sign In option in the top-right corner of the website home screen to reach gate controls fast.",
         4, 5, "web/static/index.html, app.js", "Website Home top-right Sign In", "Admin Lead"),
        ("STK-02", "Parking Attendants / Staff", "Internal", "Frontline gate & billing operators",
         "I need clear Light/Dark readability and floor-wise bay selection without UI errors or crashes.",
         4, 5, "web/static/styles.css, slots grid", "Daily shift handoff & Q09 bug log", "Admin Lead"),

        # STK-03 Facility Owner / Admin (3 rows)
        ("STK-03", "Facility Owner / Admin", "Internal", "Building, slot & tariff administrator",
         "I need to add extra building floors and add/retire uniform General parking slots safely.",
         5, 5, "services/capacity_service.py, floors", "Weekly capacity & floor summary", "Project Lead"),
        ("STK-03", "Facility Owner / Admin", "Internal", "Building, slot & tariff administrator",
         "I need strict separation of duties blocking Admin from vehicle entry/exit operations (HTTP 403).",
         5, 5, "services/auth_service.py, web/app.py", "RBAC policy & audit event trail", "Project Lead"),
        ("STK-03", "Facility Owner / Admin", "Internal", "Building, slot & tariff administrator",
         "I need configurable vehicle-type tariffs, grace rules, staff onboarding & sole-admin lockout guard.",
         5, 5, "pricing_service, employee_service", "Monthly executive KPI & CSV reports", "Project Lead"),

        # STK-04 Finance & Audit Team (2 rows)
        ("STK-04", "Finance & Audit Team", "Internal", "Revenue reconciliation & audit",
         "I need historical receipts to permanently keep the entry rate snapshot even if tariffs rise later.",
         4, 4, "database/schema.py, parking_records", "Immutable entry rate snapshot", "Facility Owner"),
        ("STK-04", "Finance & Audit Team", "Internal", "Revenue reconciliation & audit",
         "I need daily revenue trends, per-floor financial totals, audit logs & 1-click CSV exports.",
         4, 4, "services/report_service.py, audit_logs", "Monthly audit & CSV reconciliation", "Facility Owner"),

        # STK-05 Engineering Team (2 rows)
        ("STK-05", "Engineering Team", "Internal", "Website architecture & maintenance",
         "I need a pure-Python WSGI website with HTML/CSS/JS SPA and zero desktop GUI or C-compile failures.",
         5, 5, "web/app.py, web_app.py, wsgi.py", "GitHub commits & PR code reviews", "Tech Lead"),
        ("STK-05", "Engineering Team", "Internal", "Website architecture & maintenance",
         "I need safe SQLite schema migrations (v1-v4) repairing legacy FKs without breaking live data.",
         5, 5, "database/migrations.py, connection.py", "Automated migration & FK test suite", "Tech Lead"),

        # STK-06 QA & TQM Review Lead Q09 (2 rows)
        ("STK-06", "QA & TQM Review Lead (Q09)", "Internal", "Defect prevention & verification",
         "I need 100% automated regression tests passing across isolated temporary databases before release.",
         5, 5, "tests/test_*.py (12 test suites)", "Per-release regression sign-off", "QA Lead"),
        ("STK-06", "QA & TQM Review Lead (Q09)", "Internal", "Defect prevention & verification",
         "I need a persistent Q09 Bug Tracker and Module-Process FMEA showing measurable RPN reduction.",
         5, 5, "services/bug_service.py, docs/FMEA.md", "Weekly PDCA & FMEA RPN review", "QA Lead"),

        # STK-07 Course Instructor / Review Panel (2 rows)
        ("STK-07", "Course Instructor / Review Panel", "Academic", "BBAT104 TQM evaluators",
         "I need all Review 1-4 corrections reflected in a working GitHub repo, Stakeholder, FMEA & HOQ Excel sheets.",
         5, 5, "docs/, docs/tqm_deliverables/*.xlsx", "Reviews 1, 2, 3 & 4 presentations", "Student Team"),
        ("STK-07", "Course Instructor / Review Panel", "Academic", "BBAT104 TQM evaluators",
         "I need an updated .ppt presentation and direct website links for all TQM deliverables.",
         5, 5, "docs/ParkSmart_Presentation_Updated.ppt", "GitHub repo & presentation review", "Student Team"),

        # STK-08 Cloud Hosting Providers (2 rows)
        ("STK-08", "Cloud Hosting Providers", "External", "Render / Railway / PythonAnywhere",
         "I need a standard WSGI entry point, GET /api/health probe (200 OK) & non-blocking WAL SQLite mode.",
         3, 3, "wsgi.py, web/app.py, connection.py", "Automated /api/health uptime probe", "DevOps Owner"),
        ("STK-08", "Cloud Hosting Providers", "External", "Render / Railway / PythonAnywhere",
         "I need PORT, HOST & PARKSMART_DB_PATH environment support with Render, Railway & Docker manifests.",
         3, 3, "Procfile, render.yaml, Dockerfile", "Cloud build & volume persistence logs", "DevOps Owner"),

        # STK-09 Tax & Municipal Regulators (2 rows)
        ("STK-09", "Tax & Municipal Regulators", "Regulatory", "Compliance & receipt verification",
         "I need sequential unique receipt IDs and exact INR currency formatting retained in permanent logs.",
         4, 2, "services/parking_service.py, records", "On-demand CSV & SQLite archive", "Facility Owner"),
        ("STK-09", "Tax & Municipal Regulators", "Regulatory", "Compliance & receipt verification",
         "I need retired parking slots to be soft-disabled (is_enabled=0) so old tax/parking records stay intact.",
         4, 2, "services/capacity_service.py, slots", "Audit trail & historical records CSV", "Facility Owner"),

        # STK-10 Disabled / EV Drivers (2 rows)
        ("STK-10", "Disabled / EV Drivers", "External", "Accessible & priority parking users",
         "I need live open-bay counts per floor displayed clearly on the public website Home Screen.",
         2, 4, "web/static/index.html, web/app.py", "Live Home floor availability cards", "Facility Attendant"),
        ("STK-10", "Disabled / EV Drivers", "External", "Accessible & priority parking users",
         "I need unambiguous floor/slot numbering and Available/Occupied/Reserved status badges in the grid.",
         2, 4, "web/static/styles.css, slots grid", "Color-coded bay grid & signage", "Facility Attendant"),
    ]

    for idx, row in enumerate(stakeholders, start=5):
        sid, grp, cat, role, voc, inf, intr, mods, comm, own = row
        st = "body" if idx % 2 == 1 else "odd"
        stc = "body_center" if idx % 2 == 1 else "odd_center"
        score = inf * intr
        if inf >= 4 and intr >= 4:
            quad, q_style = "Manage Closely", "risk_low"
        elif inf >= 4:
            quad, q_style = "Keep Satisfied", "risk_med"
        elif intr >= 4:
            quad, q_style = "Keep Informed", "risk_high"
        else:
            quad, q_style = "Monitor", stc

        s1.row_heights[idx] = 38
        s1.set(idx, 1, sid, style="body_bold_center")
        s1.set(idx, 2, grp, style="body_bold" if idx % 2 == 1 else "odd_bold")
        s1.set(idx, 3, cat, style=stc)
        s1.set(idx, 4, role, style=st)
        s1.set(idx, 5, voc, style=st)
        s1.set(idx, 6, inf, style="num")
        s1.set(idx, 7, intr, style="num")
        s1.set(idx, 8, "", style="num_bold", formula=f"F{idx}*G{idx}", cached=score)
        s1.set(
            idx, 9, "", style=q_style,
            formula=f'IF(AND(F{idx}>=4,G{idx}>=4),"Manage Closely",IF(F{idx}>=4,"Keep Satisfied",IF(G{idx}>=4,"Keep Informed","Monitor")))',
            cached=quad,
        )
        s1.set(idx, 10, mods, style=st)
        s1.set(idx, 11, comm, style=st)
        s1.set(idx, 12, own, style=stc)

    n_stk_rows = len(stakeholders)
    stk_end_row = 4 + n_stk_rows
    stk_sum_row = stk_end_row + 1

    # Summary row
    s1.row_heights[stk_sum_row] = 26
    s1.set(stk_sum_row, 1, "SUMMARY", style="section")
    s1.set(stk_sum_row, 2, "Total Multi-VoC Entries:", style="kpi_label")
    s1.set(stk_sum_row, 3, "", style="num_bold", formula=f"COUNTA(A5:A{stk_end_row})", cached=n_stk_rows)
    s1.set(stk_sum_row, 5, "10 Unique Stakeholders Listed Across Multiple VoC Rows (Avg):", style="kpi_label")
    s1.set(stk_sum_row, 6, "", style="num_bold", formula=f"AVERAGE(F5:F{stk_end_row})", cached=round(sum(r[5] for r in stakeholders) / n_stk_rows, 1))
    s1.set(stk_sum_row, 7, "", style="num_bold", formula=f"AVERAGE(G5:G{stk_end_row})", cached=round(sum(r[6] for r in stakeholders) / n_stk_rows, 1))
    s1.set(stk_sum_row, 8, "", style="num_bold", formula=f"AVERAGE(H5:H{stk_end_row})", cached=round(sum(r[5] * r[6] for r in stakeholders) / n_stk_rows, 1))
    mc_count = sum(1 for r in stakeholders if r[5] >= 4 and r[6] >= 4)
    s1.set(stk_sum_row, 9, "", style="kpi_val", formula=f'COUNTIF(I5:I{stk_end_row},"Manage Closely")&" Manage Closely"', cached=f"{mc_count} Manage Closely")

    # --- Sheet 2: VoC to CTQ Mapping ---
    s2 = SheetSpec(name="VoC to CTQ Mapping", freeze_row=5)
    s2.set_banner(
        "ParkSmart — Voice of Customer (VoC) to Critical-To-Quality (CTQ) Mapping",
        "All 23 Multi-Row Stakeholder VoC Statements Mapped to CTQ Specifications (TQM Q09)",
        7,
    )
    h2 = ["Stakeholder ID", "Stakeholder Group", "Voice of Customer (Need)", "Quality Driver", "CTQ Target Specification", "Achieved Level", "Verification Source"]
    w2 = [15, 27, 42, 24, 32, 22, 32]
    s2.row_heights[4] = 28
    for c, (h, w) in enumerate(zip(h2, w2), start=1):
        s2.set(4, c, h, style="header")
        s2.col_widths[c] = w

    voc_rows = [
        ("STK-01", "Vehicle Drivers / Customers", "Fair vehicle-type tariff with zero rounding errors", "Billing Precision", "0.00 INR variance via Vehicle Type", "0.00 INR variance", "tests/test_pricing.py (Decimal)"),
        ("STK-01", "Vehicle Drivers / Customers", "15-min free grace period & open floor visibility", "Fair Tariff & Signage", "100% <= 15m grace + live Home floors", "100% enforced + Home SVG", "pricing_service & /api/bootstrap"),
        ("STK-01", "Vehicle Drivers / Customers", "Printable / downloadable official receipt", "Customer Transparency", "1-click Print/PDF, PNG & HTML receipt", "Print + PNG + HTML live", "web/static/app.js + parking_service"),
        ("STK-02", "Parking Attendants / Staff", "Block invalid/arbitrary plates & duplicate entries", "System Reliability", "100% RTO/BH regex & 0 dupes (409)", "Regex + HTTP 409 enforced", "tests/test_validation.py & test_parking"),
        ("STK-02", "Parking Attendants / Staff", "Top-right Sign In on Home Screen reaching gate UI", "Website Navigation", "Browser Home -> Top-Right Sign In", "Verified Home + Sign In", "web/static/index.html & test_web_app"),
        ("STK-02", "Parking Attendants / Staff", "Clear Light/Dark UI & floor-grouped slot picking", "Usability & Ergonomics", "WCAG contrast & floor slot filters", "Verified Dark/Light + Floor UI", "web/static/styles.css & app.js"),
        ("STK-03", "Facility Owner / Admin", "Add extra building floors & manage uniform slots", "Facility Scalability", "Unlimited floors + 0 occupied deletes", "GF/F1 + extra floors live", "tests/test_multi_floor_and_rbac.py"),
        ("STK-03", "Facility Owner / Admin", "Block Admin from performing gate entry/exit ops", "Separation of Duties", "0 Admin entry/exit bypasses allowed", "HTTP 403 + Service guard", "tests/test_multi_floor_and_rbac.py"),
        ("STK-03", "Facility Owner / Admin", "Configure vehicle tariffs & prevent admin lockout", "Account Continuity", "0 sole-admin lockouts + audited rates", "100% protected", "tests/test_employee.py & test_pricing"),
        ("STK-04", "Finance & Audit Team", "Historic receipts keep original entry rate snapshot", "Audit Integrity", "0% mutation of historic receipts", "Snapshot saved per entry", "database/schema.py"),
        ("STK-04", "Finance & Audit Team", "Daily revenue trends, floor totals & CSV exports", "Reconciliation Ready", "100% accurate UTF-8 CSV exports", "Live Reports + CSV API", "tests/test_reports.py"),
        ("STK-05", "Engineering Team", "Website-only deployment without desktop C-deps", "Web Portability", "Zero external C/desktop build deps", "Pure WSGI + stdlib SQLite", "requirements.txt & web/app.py"),
        ("STK-05", "Engineering Team", "Safe schema migrations (v1-v4) repairing FKs", "Schema Integrity", "0 broken FKs across legacy upgrades", "v4 FK repair verified", "tests/test_multi_floor_and_rbac.py"),
        ("STK-06", "QA & TQM Review Lead (Q09)", "100% automated regression pass rate across suites", "Defect Prevention", "All isolated DB unit/API tests pass", "71 / 71 passing (100%)", "tests/test_*.py (12 suites)"),
        ("STK-06", "QA & TQM Review Lead (Q09)", "Q09 Bug Tracker & 16-mode FMEA RPN reduction", "Risk Reduction (Q09)", "All revised FMEA RPNs <= 16", "147.4 -> 8.7 (94.1% drop)", "docs/FMEA.md & bug_service"),
        ("STK-07", "Course Instructor / Review Panel", "Review 1-4 updates + Stakeholder, FMEA & HOQ Excel", "Academic Compliance", "Valid formula .xlsx + 20-slide .ppt", "All 4 deliverables verified", "docs/ & docs/tqm_deliverables/"),
        ("STK-07", "Course Instructor / Review Panel", "Working GitHub repo & updated .ppt presentation", "Submission Access", "GitHub sync + verified 20-slide .ppt", "Synced locally + verified", "docs/ParkSmart_Presentation_Updated.ppt"),
        ("STK-08", "Cloud Hosting Providers", "Standard /api/health endpoint & SQLite WAL mode", "Production Stability", "HTTP 200 /api/health + WAL 15s lock", "Verified WSGI + WAL mode", "web/app.py & database/connection.py"),
        ("STK-08", "Cloud Hosting Providers", "PORT, HOST & PARKSMART_DB_PATH cloud config", "Cloud Portability", "Render, Railway & Docker configs", "Procfile, render.yaml, Docker", "wsgi.py & WEB_DEPLOYMENT_GUIDE.md"),
        ("STK-09", "Tax & Municipal Regulators", "Sequential unique receipt IDs & INR accuracy", "Receipt Compliance", "0 duplicate/missing receipt IDs", "Unique REC-YYYYMMDD-NNNN", "services/parking_service.py"),
        ("STK-09", "Tax & Municipal Regulators", "Preserve historic rows when retiring old slots", "Record Retention", "0% deleted historic billing rows", "Soft-retire is_enabled = 0", "tests/test_capacity.py"),
        ("STK-10", "Disabled / EV Drivers", "Live open-bay counts per floor on Home Screen", "Floor Signage", "Public Home shows live floor counts", "Home SVG + Floor cards", "web/app.py::_api_bootstrap"),
        ("STK-10", "Disabled / EV Drivers", "Clear bay numbers & status badges in slot grid", "Wayfinding Clarity", "High-contrast color + text badges", "Verified Light & Dark badges", "web/static/styles.css & app.js"),
    ]
    for idx, row in enumerate(voc_rows, start=5):
        s2.row_heights[idx] = 30
        for c, val in enumerate(row, start=1):
            st = "body_bold_center" if c == 1 else ("risk_low" if c == 6 else ("body" if idx % 2 == 1 else "odd"))
            s2.set(idx, c, val, style=st)

    # --- Sheet 3: Review 1-4 Incorporation ---
    s3 = SheetSpec(name="Review 1-4 Incorporation", freeze_row=5)
    s3.set_banner(
        "ParkSmart — Project Reviews 1 to 4 Incorporation Tracker",
        "Traceability of Changes, Bug Fixes, and Deliverables Across All TQM Review Cycles",
        6,
    )
    h3 = ["Review Stage", "Review Feedback / Requirement", "Affected Modules", "Action & Correction Implemented", "Git / Test Verification", "Status"]
    w3 = [15, 34, 28, 42, 26, 14]
    s3.row_heights[4] = 28
    for c, (h, w) in enumerate(zip(h3, w3), start=1):
        s3.set(4, c, h, style="header")
        s3.col_widths[c] = w

    review_rows = [
        ("Review 1", "Establish normalized schema, PBKDF2 auth, and Decimal pricing engine",
         "database/, services/auth_service.py, pricing_service.py",
         "Implemented 10-table SQLite DDL with FK/CHECK constraints, PBKDF2-HMAC-SHA256, and Decimal ROUND_HALF_UP billing.",
         "Commit dfb85a0 / 5eb6b70", "Incorporated"),
        ("Review 2", "Resolve Matplotlib build failure on Python 3.14 & Toast geometry crash",
         "ui/components/vector_chart.py, ui/components/toast.py",
         "Built native Canvas DonutChart & BarChart; rewrote Toast positioning with .place() instead of .pack() inside grid containers.",
         "Commit b914d50 & 5c07112", "Incorporated"),
        ("Review 2", "Fix Light Mode sidebar text visibility & Edit Slot modal clipped button",
         "ui/main_window.py, ui/slots_view.py",
         "Updated nav text_color to (#111827, #E5E7EB) for high contrast; expanded Edit Slot dialog from 380x380 to 420x500.",
         "Commit cc1eb59", "Incorporated"),
        ("Review 2", "Add dynamic capacity safety, employee lockout protection & Q09 Bug Tracker",
         "services/capacity_service.py, employee_service.py, bug_service.py",
         "Added pre-contraction occupancy checks, last-admin deactivation block, and persistent SQLite Q09 defect register.",
         "63/63 initial tests passing", "Incorporated"),
        ("Review 3 & 4", "Make project uploadable & runnable as a live website",
         "web/, web_app.py, wsgi.py, Procfile, render.yaml, Dockerfile",
         "Created pure-Python WSGI app + responsive Dark/Light HTML/CSS/JS frontend + signed cookie sessions + Render/Railway/PythonAnywhere/Docker configs.",
         "Commit 1f368f8 + test_web_app", "Completed"),
        ("Review 3 & 4", "Fix date sensitivity in report unit tests",
         "tests/test_reports.py",
         "Replaced hardcoded 2026-10-31 date with dynamic datetime.now() date so revenue tests pass on every date.",
         "65/65 tests passing", "Completed"),
        ("Review 3 & 4", "Provide Stakeholder Excel Sheet, Module FMEA Excel (RPN), & House of Quality",
         "docs/tqm_deliverables/*.xlsx, docs/HOUSE_OF_QUALITY.md",
         "Created formula-driven Excel workbooks for all 10 Stakeholders, 16-item Module-Process FMEA, and 10x10 QFD House of Quality.",
         "Verified & updated (.xlsx)", "Completed"),
        ("Review 3 & 4", "Upgrade to Website-Only Multi-Floor System, Strict RBAC, RTO/BH Plates & Receipts",
         "database/migrations.py (v2-v4), services/, utils/validators.py, web/",
         "Added multi-floor building support, uniform slots, vehicle-type pricing, strict Admin vs Attendant 403 RBAC, RTO/BH regex, Print/PNG/HTML receipts & Home Screen + top-right Sign In.",
         "71/71 tests + live HTTP 200", "Completed"),
    ]
    for idx, row in enumerate(review_rows, start=5):
        s3.row_heights[idx] = 36
        for c, val in enumerate(row, start=1):
            st = "body_bold_center" if c == 1 else ("risk_low" if c == 6 else ("body" if idx % 2 == 1 else "odd"))
            s3.set(idx, c, val, style=st)

    wb.add_sheet(s1)
    wb.add_sheet(s2)
    wb.add_sheet(s3)
    wb.save(str(out_path))


# =============================================================================
# 2. MODULE-MAPPED FMEA EXCEL WORKBOOK
# =============================================================================
def build_fmea_workbook(out_path: Path):
    wb = WorkbookBuilder()

    # --- Sheet 1: Module-Process FMEA ---
    s1 = SheetSpec(name="Module-Process FMEA", freeze_row=5)
    s1.set_banner(
        "ParkSmart — Module & Process Failure Mode and Effects Analysis (FMEA)",
        "AIAG/VDA Standard | RPN = Severity (S) x Occurrence (O) x Detection (D) | Mapped to Modules & Processes",
        19,
    )

    headers = [
        "Item ID", "Layer", "Project Module (File)", "Process / Function",
        "Potential Failure Mode", "Potential Failure Effects", "Potential Causes",
        "Init S", "Init O", "Init D", "Initial RPN", "Initial Risk",
        "Corrective Action (Poka-Yoke Control)", "Verification Test / Artifact",
        "Rev S'", "Rev O'", "Rev D'", "Revised RPN", "RPN Reduction %",
    ]
    widths = [10, 13, 27, 23, 30, 30, 28, 8, 8, 8, 12, 12, 36, 26, 8, 8, 8, 12, 14]
    s1.row_heights[4] = 32
    for c, (h, w) in enumerate(zip(headers, widths), start=1):
        s1.set(4, c, h, style="header")
        s1.col_widths[c] = w

    fmea_items = [
        ("F-01", "Services", "services/capacity_service.py", "update_capacity()",
         "Deleting a parking slot while a vehicle is actively parked",
         "Vehicle record orphaned; loss of active occupancy & exit billing tracking",
         "Admin reduces capacity without checking live slot occupancy",
         8, 5, 6,
         "Added pre-contraction check: if any candidate slot is not 'Available' or has active record, raise CapacityError and abort.",
         "test_capacity.py::test_reject_reduction_if_slot_is_occupied",
         8, 1, 2),
        ("F-02", "Services", "services/capacity_service.py", "update_capacity()",
         "Hard-deleting slots referenced by historical parking records",
         "Foreign key IntegrityError; past receipts lose slot metadata",
         "SQLite ON DELETE RESTRICT blocks deletion or CASCADE wipes history",
         9, 4, 5,
         "Implemented safe slot retirement: slots with history are soft-disabled (is_enabled=0, status='Maintenance') instead of deleted.",
         "test_capacity.py::test_preserves_historical_records_on_reduction",
         9, 1, 1),
        ("F-03", "Services", "services/pricing_service.py", "calculate_bill()",
         "Floating-point rounding drift (e.g. 30.0000004 INR)",
         "Customer overcharging/undercharging & financial reconciliation mismatch",
         "Binary IEEE-754 float arithmetic during rate * multiplier calculation",
         6, 7, 4,
         "Refactored all billing math to decimal.Decimal with explicit quantize('0.01', ROUND_HALF_UP).",
         "test_pricing.py::test_hourly_rounding_and_calculation",
         6, 1, 1),
        ("F-04", "Services", "services/parking_service.py", "register_entry()",
         "Same vehicle registered twice concurrently in two slots",
         "Double slot allocation & inaccurate occupancy count",
         "Attendant submits duplicate check-in without checking active records",
         7, 6, 4,
         "Added active check get_active_by_vehicle() in register_entry(); raises DuplicateVehicleError (HTTP 409 in Web).",
         "test_parking.py::test_duplicate_vehicle_prevention",
         7, 1, 1),
        ("F-05", "Services", "services/employee_service.py", "toggle_status()",
         "Administrator deactivates the only active Admin account",
         "Total system lockout; no user can manage capacity, pricing, or staff",
         "Missing cardinality guard before setting is_active=0",
         9, 3, 5,
         "Added immutable safeguard: block deactivation whenever count_active_admins() <= 1.",
         "test_employee.py::test_toggle_status_and_protect_only_admin",
         9, 1, 1),
        ("F-06", "Security", "utils/security.py", "hash_password()",
         "Plaintext or unsalted password leakage from SQLite file",
         "Unauthorized access & credential compromise across accounts",
         "Storing raw passwords or reusing static salts",
         10, 3, 4,
         "Enforced PBKDF2-HMAC-SHA256 (100,000 iterations) with unique 16-byte random salt & constant-time compare_digest.",
         "test_auth.py::test_salt_uniqueness",
         10, 1, 1),
        ("F-07", "Security", "utils/validators.py", "validate_parking_fee()",
         "Negative, NaN, or oversized parking rate accepted",
         "Corrupt financial metrics or negative customer invoices",
         "Missing numeric boundary validation on form input",
         7, 4, 4,
         "Added Decimal boundary check (0.00 <= rate <= 100,000) in validators.py plus SQLite CHECK(base_hourly_rate >= 0.0).",
         "test_validation.py::test_parking_fee_validation",
         7, 1, 1),
        ("F-08", "Database", "database/connection.py", "get_connection()",
         "SQLite 'database is locked' failure on concurrent web/UI writes",
         "Aborted check-in or checkout transactions under load",
         "Default SQLite rollback journal blocking concurrent readers/writers",
         7, 4, 4,
         "Enabled PRAGMA journal_mode=WAL, synchronous=NORMAL, 15s busy timeout, and per-request connections in web/app.py.",
         "database/connection.py + test_database.py",
         7, 1, 2),
        ("F-09", "Database", "database/repositories.py", "SQL queries / schema",
         "SQL injection or orphaned foreign-key record insertion",
         "Database corruption or unauthorized query manipulation",
         "String-interpolated SQL or disabled SQLite FK PRAGMA",
         9, 3, 4,
         "Enforced 100% parameterized (?) queries across all repositories and PRAGMA foreign_keys = ON on every connection.",
         "test_database.py::test_foreign_key_enforcement",
         9, 1, 1),
        ("F-10", "Desktop UI", "ui/components/toast.py", "Toast.pack()",
         "TclError crash when Toast uses .pack() inside a .grid() view",
         "Vehicle registration succeeds in DB but UI throws error banner",
         "Mixing pack and grid geometry managers in CustomTkinter frame",
         6, 6, 5,
         "Rewrote Toast to use .place(relx=0.5, y=14, anchor='n') with safe no-op pack()/grid() compatibility overrides.",
         "test_ui_components.py::test_toast_component",
         6, 1, 1),
        ("F-11", "Desktop UI", "ui/main_window.py & slots_view.py", "Sidebar & Pricing Modal",
         "Light Mode sidebar text invisible & Save button clipped in Edit Slot",
         "Users cannot read menu items in Light Mode or save slot rate edits",
         "Low-contrast gray80 tuple in light mode & fixed 380px modal height",
         5, 6, 4,
         "Updated nav text_color to (#111827, #E5E7EB) and expanded Edit Slot modal geometry to 420x500; mirrored in Web CSS.",
         "ui/main_window.py + ui/slots_view.py",
         5, 1, 1),
        ("F-12", "Web Layer", "web/session.py & web/app.py", "resolve_authenticated_user()",
         "Deactivated user or tampered cookie retains access to admin API",
         "Unauthorized capacity, pricing, or employee changes over HTTP",
         "Trusting client-side role claim without live DB check or HMAC",
         9, 4, 4,
         "Signed HttpOnly cookies with HMAC-SHA256; every API request re-verifies user.is_active in SQLite and runs AuthService RBAC.",
         "test_web_app.py::test_first_run_setup_rbac_and_full_parking_flow",
         9, 1, 1),
        ("F-13", "Web Layer", "web/app.py", "_handle_static()",
         "Path traversal (../) exposing SQLite database or config files",
         "Sensitive database or source code leak over public web server",
         "Unvalidated static URL path joining",
         9, 3, 5,
         "Restricted static asset whitelist & Path.resolve() prefix guard inside web/static directory.",
         "web/app.py::_handle_static()",
         9, 1, 1),
        ("F-14", "QA & Reports", "services/report_service.py & tests", "get_daily_revenue_trend()",
         "Date-dependent revenue tests failing after Oct 2026 / XSS in web tables",
         "False regression failures & unsafe HTML rendering of plates/bugs",
         "Hardcoded test fixture dates & unescaped DOM interpolation",
         6, 4, 4,
         "Parameterized test dates with datetime.now() and enforced escapeHtml() across all dynamic web templates.",
         "tests/test_reports.py + web/static/app.js",
         6, 1, 1),
        ("F-15", "Database", "database/migrations.py", "migrate_v4_repair_fk()",
         "Legacy FK pointing to dropped main.parking_slots_legacy_v2 blocks entry INSERT",
         "Attendant receives 'no such table: main.parking_slots_legacy_v2' on entry",
         "SQLite table rename during v2/v3 altered child FK reference without rebuilding table",
         9, 4, 5,
         "Implemented v4 migration detecting stale FK references and safely rebuilding parking_records pointing to parking_slots.",
         "test_multi_floor_and_rbac.py",
         9, 1, 1),
        ("F-16", "Services", "services/parking_service.py & validators.py", "register_entry() / validate_plate()",
         "Admin performs gate check-in OR invalid/arbitrary vehicle number stored",
         "Duty-separation breach & malformed plate records blocking traffic audit",
         "Missing service-level attendant guard and permissive plate length check",
         8, 5, 4,
         "Enforced AuthService.require_attendant_only() (HTTP 403 for Admin) and strict RTO / Bharat BH regex validation.",
         "test_multi_floor_and_rbac.py + test_validation.py",
         8, 1, 1),
    ]

    for idx, item in enumerate(fmea_items, start=5):
        (fid, layer, mod, proc, mode, eff, cause, isv, ioc, idt, ctrl, ver, rsv, roc, rdt) = item
        irpn = isv * ioc * idt
        rrpn = rsv * roc * rdt
        red_pct = (irpn - rrpn) / irpn
        tier = "Critical" if irpn >= 200 else ("High" if irpn >= 120 else ("Medium" if irpn >= 60 else "Low"))
        t_style = "risk_crit" if irpn >= 200 else ("risk_high" if irpn >= 120 else ("risk_med" if irpn >= 60 else "risk_low"))
        st = "body" if idx % 2 == 1 else "odd"
        stc = "body_center" if idx % 2 == 1 else "odd_center"

        s1.row_heights[idx] = 42
        s1.set(idx, 1, fid, style="body_bold_center")
        s1.set(idx, 2, layer, style=stc)
        s1.set(idx, 3, mod, style=st)
        s1.set(idx, 4, proc, style=st)
        s1.set(idx, 5, mode, style=st)
        s1.set(idx, 6, eff, style=st)
        s1.set(idx, 7, cause, style=st)
        s1.set(idx, 8, isv, style="num")
        s1.set(idx, 9, ioc, style="num")
        s1.set(idx, 10, idt, style="num")
        s1.set(idx, 11, "", style="num_bold", formula=f"H{idx}*I{idx}*J{idx}", cached=irpn)
        s1.set(
            idx, 12, "", style=t_style,
            formula=f'IF(K{idx}>=200,"Critical",IF(K{idx}>=120,"High",IF(K{idx}>=60,"Medium","Low")))',
            cached=tier,
        )
        s1.set(idx, 13, ctrl, style=st)
        s1.set(idx, 14, ver, style=st)
        s1.set(idx, 15, rsv, style="num")
        s1.set(idx, 16, roc, style="num")
        s1.set(idx, 17, rdt, style="num")
        s1.set(idx, 18, "", style="risk_low", formula=f"O{idx}*P{idx}*Q{idx}", cached=rrpn)
        s1.set(idx, 19, "", style="pct_bold", formula=f"IF(K{idx}>0,(K{idx}-R{idx})/K{idx},0)", cached=round(red_pct, 4))

    n_fmea = len(fmea_items)
    end_row = 4 + n_fmea
    sum_row = end_row + 1
    avg_irpn = sum(i[7] * i[8] * i[9] for i in fmea_items) / n_fmea
    avg_rrpn = sum(i[12] * i[13] * i[14] for i in fmea_items) / n_fmea

    s1.row_heights[sum_row] = 26
    s1.set(sum_row, 1, "TOTAL / AVG", style="section")
    s1.set(sum_row, 5, f"{n_fmea} Failure Modes Mapped Across 6 System Layers", style="kpi_label")
    s1.set(sum_row, 8, "", style="num_bold", formula=f"AVERAGE(H5:H{end_row})", cached=round(sum(i[7] for i in fmea_items) / n_fmea, 1))
    s1.set(sum_row, 9, "", style="num_bold", formula=f"AVERAGE(I5:I{end_row})", cached=round(sum(i[8] for i in fmea_items) / n_fmea, 1))
    s1.set(sum_row, 10, "", style="num_bold", formula=f"AVERAGE(J5:J{end_row})", cached=round(sum(i[9] for i in fmea_items) / n_fmea, 1))
    s1.set(sum_row, 11, "", style="num_bold", formula=f"AVERAGE(K5:K{end_row})", cached=round(avg_irpn, 1))
    s1.set(sum_row, 15, "", style="num_bold", formula=f"AVERAGE(O5:O{end_row})", cached=round(sum(i[12] for i in fmea_items) / n_fmea, 1))
    s1.set(sum_row, 16, "", style="num_bold", formula=f"AVERAGE(P5:P{end_row})", cached=round(sum(i[13] for i in fmea_items) / n_fmea, 1))
    s1.set(sum_row, 17, "", style="num_bold", formula=f"AVERAGE(Q5:Q{end_row})", cached=round(sum(i[14] for i in fmea_items) / n_fmea, 1))
    s1.set(sum_row, 18, "", style="num_bold", formula=f"AVERAGE(R5:R{end_row})", cached=round(avg_rrpn, 1))
    s1.set(sum_row, 19, "", style="pct_bold", formula=f"(K{sum_row}-R{sum_row})/K{sum_row}", cached=round((avg_irpn - avg_rrpn) / avg_irpn, 4))

    # --- Sheet 2: Module Risk Summary ---
    s2 = SheetSpec(name="Module Risk Summary", freeze_row=5)
    s2.set_banner(
        "ParkSmart — FMEA Risk Aggregation by Architecture Layer",
        "Dynamic Formula Rollup from 'Module-Process FMEA' Sheet",
        6,
    )
    h2 = ["Architecture Layer", "Failure Modes Count", "Total Initial RPN", "Avg Initial RPN", "Avg Revised RPN", "Layer Risk Reduction %"]
    w2 = [24, 20, 18, 18, 18, 22]
    s2.row_heights[4] = 28
    for c, (h, w) in enumerate(zip(h2, w2), start=1):
        s2.set(4, c, h, style="header")
        s2.col_widths[c] = w

    layers = ["Services", "Security", "Database", "Desktop UI", "Web Layer", "QA & Reports"]
    for idx, layer in enumerate(layers, start=5):
        matching = [x for x in fmea_items if x[1] == layer]
        cnt = len(matching)
        tot_i = sum(x[7] * x[8] * x[9] for x in matching)
        avg_i = tot_i / cnt
        avg_r = sum(x[12] * x[13] * x[14] for x in matching) / cnt
        red = (avg_i - avg_r) / avg_i

        s2.row_heights[idx] = 24
        s2.set(idx, 1, layer, style="body_bold")
        s2.set(idx, 2, "", style="num", formula=f"COUNTIF('Module-Process FMEA'!$B$5:$B${end_row},A{idx})", cached=cnt)
        s2.set(idx, 3, "", style="num", formula=f"SUMIF('Module-Process FMEA'!$B$5:$B${end_row},A{idx},'Module-Process FMEA'!$K$5:$K${end_row})", cached=tot_i)
        s2.set(idx, 4, "", style="num", formula=f"AVERAGEIF('Module-Process FMEA'!$B$5:$B${end_row},A{idx},'Module-Process FMEA'!$K$5:$K${end_row})", cached=round(avg_i, 1))
        s2.set(idx, 5, "", style="risk_low", formula=f"AVERAGEIF('Module-Process FMEA'!$B$5:$B${end_row},A{idx},'Module-Process FMEA'!$R$5:$R${end_row})", cached=round(avg_r, 1))
        s2.set(idx, 6, "", style="pct_bold", formula=f"(D{idx}-E{idx})/D{idx}", cached=round(red, 4))

    s2.row_heights[12] = 24
    s2.set(12, 1, "OVERALL SYSTEM", style="section")
    s2.set(12, 2, "", style="num_bold", formula="SUM(B5:B10)", cached=n_fmea)
    s2.set(12, 3, "", style="num_bold", formula="SUM(C5:C10)", cached=sum(x[7] * x[8] * x[9] for x in fmea_items))
    s2.set(12, 4, "", style="num_bold", formula=f"AVERAGE('Module-Process FMEA'!K5:K{end_row})", cached=round(avg_irpn, 1))
    s2.set(12, 5, "", style="num_bold", formula=f"AVERAGE('Module-Process FMEA'!R5:R{end_row})", cached=round(avg_rrpn, 1))
    s2.set(12, 6, "", style="pct_bold", formula="(D12-E12)/D12", cached=round((avg_irpn - avg_rrpn) / avg_irpn, 4))

    wb.add_sheet(s1)
    wb.add_sheet(s2)
    wb.save(str(out_path))


# =============================================================================
# 3. HOUSE OF QUALITY (HOQ / QFD) EXCEL WORKBOOK
# =============================================================================
def build_hoq_workbook(out_path: Path):
    wb = WorkbookBuilder()

    hows = [
        "Decimal Billing Engine",
        "PBKDF2 & Cookie Security",
        "SQLite FK, CHECK & WAL",
        "Backend RBAC Guards",
        "Safe Capacity Guard",
        "Poka-Yoke Validators",
        "Automated Unittest (71)",
        "Q09 Defect Tracker",
        "Responsive Website + Home",
        "WSGI & Cloud Deployment",
    ]

    # --- Sheet 1: House of Quality (QFD) ---
    s1 = SheetSpec(name="House of Quality (QFD)", freeze_row=16, freeze_col=5)
    s1.set_banner(
        "ParkSmart — House of Quality (QFD Matrix)",
        "Roof Correlations + Customer Requirements (WHATs) vs Engineering Characteristics (HOWs) + Competitive Benchmark",
        17,
    )

    # Roof correlation upper-triangular block (Rows 4..14)
    s1.merge(4, 1, 4, 4)
    s1.set(4, 1, "ROOF CORRELATION MATRIX (HOW vs HOW)", style="section")
    for c in range(2, 5):
        s1.set(4, c, "", style="section")
    for idx, how_name in enumerate(hows, start=5):
        s1.set(4, idx, f"H{idx - 4:02d}", style="header")

    # Correlation pairs: (i, j) 0-based -> symbol ("++", "+", "")
    corr_map = {
        (0, 6): "++", (0, 5): "+",
        (1, 3): "++", (1, 9): "+", (1, 6): "+",
        (2, 4): "++", (2, 5): "+", (2, 6): "++",
        (3, 6): "+", (3, 9): "+",
        (4, 6): "++", (4, 7): "+",
        (5, 6): "++", (5, 8): "+",
        (6, 7): "++", (6, 9): "+",
        (7, 8): "+",
        (8, 9): "++",
    }

    s1.row_heights[4] = 24
    for i, how_name in enumerate(hows):
        r = 5 + i
        s1.row_heights[r] = 19
        s1.merge(r, 1, r, 3)
        s1.set(r, 1, f"H{i + 1:02d}: {how_name}", style="kpi_label")
        s1.set(r, 2, "", style="kpi_label")
        s1.set(r, 3, "", style="kpi_label")
        s1.set(r, 4, f"H{i + 1:02d}", style="body_bold_center")
        for j in range(len(hows)):
            c = 5 + j
            if j == i:
                s1.set(r, c, "●", style="matrix_none")
            elif j > i:
                sym = corr_map.get((i, j), "")
                st = "matrix_strong" if sym == "++" else ("matrix_mod" if sym == "+" else "body_center")
                s1.set(r, c, sym, style=st)
            else:
                s1.set(r, c, "", style="matrix_none")

    # Main QFD matrix header on Row 15
    s1.row_heights[15] = 44
    s1.set(15, 1, "Req ID", style="header")
    s1.set(15, 2, "Customer Requirement (WHATs)", style="header")
    s1.set(15, 3, "Imp (1-5)", style="header")
    s1.set(15, 4, "Rel Wt %", style="header")
    for j, how_name in enumerate(hows, start=5):
        s1.set(15, j, f"H{j - 4:02d}\n{how_name}", style="header")
    s1.set(15, 15, "ParkSmart (Us)", style="header")
    s1.set(15, 16, "Manual Register", style="header")
    s1.set(15, 17, "Legacy App", style="header")

    col_widths = {1: 10, 34: 34}
    s1.col_widths[1] = 10
    s1.col_widths[2] = 36
    s1.col_widths[3] = 10
    s1.col_widths[4] = 11
    for c in range(5, 15):
        s1.col_widths[c] = 14
    s1.col_widths[15] = 14
    s1.col_widths[16] = 14
    s1.col_widths[17] = 12

    # Relationship matrix rows (Rows 16..25): weights 9=Strong, 3=Moderate, 1=Weak, 0=None
    whats = [
        ("CR-01", "Exact billing & grace period with zero rounding errors", 5, [9, 0, 3, 0, 0, 9, 9, 3, 1, 0], 5, 2, 3),
        ("CR-02", "Zero double-booking or orphaned vehicle records", 5, [0, 0, 9, 1, 3, 9, 9, 3, 1, 0], 5, 1, 3),
        ("CR-03", "Dynamic slot capacity expansion & safe reduction", 4, [1, 0, 9, 3, 9, 3, 9, 1, 3, 0], 5, 2, 1),
        ("CR-04", "Secure password storage & role-based staff access", 5, [0, 9, 3, 9, 0, 3, 9, 1, 1, 3], 5, 1, 2),
        ("CR-05", "Browser / live website access & cloud deployability", 4, [0, 9, 3, 9, 0, 3, 9, 1, 9, 9], 5, 1, 1),
        ("CR-06", "Fast entry/exit search & printable official receipts", 4, [3, 0, 9, 1, 0, 3, 3, 1, 9, 3], 5, 2, 3),
        ("CR-07", "Accessible Dark/Light UI without clipped dialogs", 4, [0, 0, 1, 0, 0, 1, 3, 3, 9, 3], 5, 2, 2),
        ("CR-08", "Proactive bug logging & defect reduction (Q09)", 5, [1, 1, 3, 1, 3, 3, 9, 9, 3, 1], 5, 1, 2),
        ("CR-09", "Audit trail & 1-click CSV financial analytics", 4, [3, 1, 9, 3, 1, 1, 3, 3, 3, 3], 5, 1, 2),
        ("CR-10", "Reliable zero-C-compile setup on Windows & Cloud", 4, [1, 1, 3, 0, 0, 1, 9, 3, 3, 9], 5, 4, 2),
    ]

    total_imp = sum(w[2] for w in whats)
    for idx, (cid, cname, imp, rels, b_us, b_man, b_leg) in enumerate(whats, start=16):
        s1.row_heights[idx] = 28
        s1.set(idx, 1, cid, style="body_bold_center")
        s1.set(idx, 2, cname, style="body" if idx % 2 == 0 else "odd")
        s1.set(idx, 3, imp, style="num_bold")
        s1.set(idx, 4, "", style="pct", formula=f"C{idx}/SUM($C$16:$C$25)", cached=round(imp / total_imp, 4))
        for j, val in enumerate(rels, start=5):
            st = "matrix_strong" if val == 9 else ("matrix_mod" if val == 3 else ("matrix_weak" if val == 1 else "matrix_none"))
            s1.set(idx, j, val, style=st)
        s1.set(idx, 15, b_us, style="risk_low")
        s1.set(idx, 16, b_man, style="num")
        s1.set(idx, 17, b_leg, style="num")

    # Technical Importance Row (Row 26), Rel Weight % (Row 27), Rank (Row 28), Target (Row 29), Achieved (Row 30)
    tech_scores = [
        sum(whats[r][2] * whats[r][3][j] for r in range(len(whats)))
        for j in range(len(hows))
    ]
    total_tech = sum(tech_scores)
    ranks = [1 + sum(1 for other in tech_scores if other > sc) for sc in tech_scores]

    s1.row_heights[26] = 24
    s1.row_heights[27] = 24
    s1.row_heights[28] = 24
    s1.row_heights[29] = 34
    s1.row_heights[30] = 34

    s1.merge(26, 1, 26, 2)
    s1.merge(27, 1, 27, 2)
    s1.merge(28, 1, 28, 2)
    s1.merge(29, 1, 29, 2)
    s1.merge(30, 1, 30, 2)

    s1.set(26, 1, "Absolute Technical Importance", style="section")
    s1.set(26, 2, "", style="section")
    s1.set(26, 3, "", style="num_bold", formula="SUM(C16:C25)", cached=total_imp)
    s1.set(26, 4, "", style="pct_bold", formula="SUM(D16:D25)", cached=1.0)

    s1.set(27, 1, "Relative Technical Weight %", style="kpi_label")
    s1.set(27, 2, "", style="kpi_label")
    s1.set(27, 3, "-", style="body_center")
    s1.set(27, 4, "", style="pct_bold", formula="SUM(E27:N27)", cached=1.0)

    s1.set(28, 1, "Engineering Priority Rank", style="kpi_label")
    s1.set(28, 2, "", style="kpi_label")
    s1.set(28, 3, "-", style="body_center")
    s1.set(28, 4, "-", style="body_center")

    s1.set(29, 1, "Engineering Target Specification", style="kpi_label")
    s1.set(29, 2, "", style="kpi_label")
    s1.set(29, 3, "-", style="body_center")
    s1.set(29, 4, "-", style="body_center")

    s1.set(30, 1, "Actual Achieved Performance", style="kpi_label")
    s1.set(30, 2, "", style="kpi_label")
    s1.set(30, 3, "-", style="body_center")
    s1.set(30, 4, "-", style="body_center")

    targets = [
        "0.00 INR error",
        "100k PBKDF2 + HMAC",
        "100% FK + WAL",
        "0 bypasses",
        "0 lost active slots",
        "100% inputs checked",
        "100% test pass",
        "Full lifecycle log",
        "0 clipped UI controls",
        "Cloud + Local ready",
    ]
    achieved = [
        "Decimal ROUND_HALF_UP",
        "PBKDF2 + HttpOnly",
        "SQLite PRAGMA ON",
        "Backend 403 guards",
        "Soft-retire + Multi-floor",
        "RTO/BH + Decimal check",
        "71 / 71 passing",
        "BUG-001..008 tracked",
        "Home + Light/Dark Web",
        "WSGI + Render/Docker",
    ]

    for j in range(len(hows)):
        c = 5 + j
        cl = col_letter(c)
        s1.set(26, c, "", style="num_bold", formula=f"SUMPRODUCT($C$16:$C$25,{cl}16:{cl}25)", cached=tech_scores[j])
        s1.set(27, c, "", style="pct_bold", formula=f"{cl}26/SUM($E$26:$N$26)", cached=round(tech_scores[j] / total_tech, 4))
        s1.set(28, c, "", style="kpi_val", formula=f"RANK({cl}26,$E$26:$N$26)", cached=ranks[j])
        s1.set(29, c, targets[j], style="body_center")
        s1.set(30, c, achieved[j], style="risk_low")

    # Benchmark averages on row 26
    s1.set(26, 15, "", style="risk_low", formula="AVERAGE(O16:O25)", cached=round(sum(w[4] for w in whats) / len(whats), 1))
    s1.set(26, 16, "", style="num_bold", formula="AVERAGE(P16:P25)", cached=round(sum(w[5] for w in whats) / len(whats), 1))
    s1.set(26, 17, "", style="num_bold", formula="AVERAGE(Q16:Q25)", cached=round(sum(w[6] for w in whats) / len(whats), 1))

    # --- Sheet 2: QFD Legend & Rationale ---
    s2 = SheetSpec(name="HOQ Guide & Rationale", freeze_row=5)
    s2.set_banner(
        "ParkSmart — House of Quality Methodology & Priority Interpretation",
        "QFD Scoring Scale, Roof Correlation Rationale & Engineering Decisions",
        4,
    )
    h2 = ["Section", "Symbol / Item", "Definition / Meaning", "ParkSmart Application"]
    w2 = [20, 18, 36, 48]
    s2.row_heights[4] = 28
    for c, (h, w) in enumerate(zip(h2, w2), start=1):
        s2.set(4, c, h, style="header")
        s2.col_widths[c] = w

    guide_rows = [
        ("Relationship Scale", "9 (Strong)", "Direct, critical engineering impact on customer requirement", "Used when a module directly prevents a high-severity defect (e.g. Decimal Engine -> Exact Billing)."),
        ("Relationship Scale", "3 (Moderate)", "Supporting or indirect impact on customer requirement", "Used for secondary contributors such as validators supporting receipt generation."),
        ("Relationship Scale", "1 (Weak)", "Minor supportive relationship", "Used for ancillary coupling across UI and backend services."),
        ("Relationship Scale", "0 (None)", "No direct dependency", "Maintains decoupled layered architecture."),
        ("Roof Correlation", "++ (Strong +)", "Strong positive engineering synergy", "Example: Decimal Billing + Automated 71-Test Suite; Responsive Web + Pure-Python WSGI Web."),
        ("Roof Correlation", "+ (Positive)", "Helpful complementary engineering design", "Example: PBKDF2 + WSGI Cloud Deployment; Validators + SQLite CHECK Constraints."),
        ("Top Priority HOWs", "Rank #1: Test Suite", "Highest Technical Importance Score across all WHATs", "Automated regression suite (71/71 passing) reinforces every reliability, security, and UI requirement."),
        ("Top Priority HOWs", "Rank #2: SQLite FK+WAL", "Second-highest QFD score", "Guarantees zero orphaned records, safe capacity shrinking, and lock-free concurrency."),
        ("Benchmark Result", "5.0 vs 1.7 / 2.1", "ParkSmart (5.0) vs Paper Register (1.7) & Legacy App (2.1)", "Outperforms alternatives across dynamic capacity, cloud web access, and defect prevention (Q09)."),
    ]
    for idx, row in enumerate(guide_rows, start=5):
        s2.row_heights[idx] = 30
        for c, val in enumerate(row, start=1):
            st = "body_bold" if c <= 2 else ("body" if idx % 2 == 1 else "odd")
            s2.set(idx, c, val, style=st)

    wb.add_sheet(s1)
    wb.add_sheet(s2)
    wb.save(str(out_path))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    stakeholder_path = OUT_DIR / "ParkSmart_Stakeholder_Analysis.xlsx"
    fmea_path = OUT_DIR / "ParkSmart_FMEA_Analysis.xlsx"
    hoq_path = OUT_DIR / "ParkSmart_House_of_Quality.xlsx"

    build_stakeholder_workbook(stakeholder_path)
    build_fmea_workbook(fmea_path)
    build_hoq_workbook(hoq_path)

    print(f"Generated: {stakeholder_path}")
    print(f"Generated: {fmea_path}")
    print(f"Generated: {hoq_path}")


if __name__ == "__main__":
    main()
