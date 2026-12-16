"""
ParkSmart — Pure-Python WSGI Web Application & REST API
=======================================================
Exposes ParkSmart's existing domain services (auth, parking, slots, capacity,
pricing, employees, bug tracker, reports) over a clean JSON/HTTP interface and
serves the responsive browser frontend.
"""

from dataclasses import asdict
import json
import mimetypes
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote

from config.settings import (
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    CURRENCY_SYMBOL,
    DATABASE_PATH,
    LOG_DIR,
    QUALITY_GOAL,
    SLOT_CATEGORIES,
    VEHICLE_TYPES,
)
from database.connection import get_connection
from database.migrations import apply_migrations
from database.repositories import ParkingRecordRepository, SettingsRepository, SlotRepository
from database.schema import initialize_database
from models.user import User
from services.auth_service import AuthService
from services.bug_service import BugService
from services.capacity_service import CapacityService
from services.employee_service import EmployeeService
from services.parking_service import ParkingService
from services.pricing_service import PricingService
from services.report_service import ReportService
from utils.exceptions import (
    AuthenticationError,
    CapacityError,
    DatabaseError,
    DuplicateVehicleError,
    ParkSmartError,
    PermissionDeniedError,
    PricingError,
    SlotUnavailableError,
    ValidationError,
)
from utils.helpers import format_duration
from utils.logger import log_error
from web.session import (
    build_session_cookie_header,
    create_session_token,
    get_or_create_secret_key,
    resolve_authenticated_user,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY_BYTES = 1024 * 1024  # 1 MB

HTTP_STATUS_TEXT = {
    200: "200 OK",
    201: "201 Created",
    400: "400 Bad Request",
    401: "401 Unauthorized",
    403: "403 Forbidden",
    404: "404 Not Found",
    405: "405 Method Not Allowed",
    409: "409 Conflict",
    413: "413 Payload Too Large",
    500: "500 Internal Server Error",
}

ERROR_STATUS_MAP = (
    (AuthenticationError, 401),
    (PermissionDeniedError, 403),
    (DuplicateVehicleError, 409),
    (SlotUnavailableError, 409),
    (CapacityError, 409),
    (ValidationError, 400),
    (PricingError, 400),
    (DatabaseError, 500),
)


def serialize_user(user: User) -> Dict[str, Any]:
    """Serializes a User model safely (never exposing password_hash or salt)."""
    return {
        "user_id": user.user_id,
        "username": user.username,
        "full_name": user.full_name,
        "role_id": user.role_id,
        "role_name": user.role_name,
        "is_admin": user.is_admin,
        "is_active": user.is_active,
        "created_at": user.created_at,
    }


def serialize_record(rec) -> Dict[str, Any]:
    """Serializes a ParkingRecord model with friendly duration formatting."""
    data = asdict(rec)
    data["is_currently_parked"] = rec.is_currently_parked
    data["duration_formatted"] = (
        format_duration(rec.total_duration_minutes)
        if rec.total_duration_minutes is not None
        else None
    )
    return data


def _read_json_body(environ: dict) -> Dict[str, Any]:
    """Reads and parses JSON body from a WSGI request."""
    raw_len = environ.get("CONTENT_LENGTH") or "0"
    try:
        length = int(raw_len)
    except ValueError:
        raise ValidationError("Invalid Content-Length header.")

    if length > MAX_BODY_BYTES:
        raise ValidationError("Request payload exceeds 1 MB limit.")
    if length <= 0:
        return {}

    body_bytes = environ["wsgi.input"].read(length)
    if not body_bytes:
        return {}
    try:
        parsed = json.loads(body_bytes.decode("utf-8"))
    except Exception:
        raise ValidationError("Invalid JSON request body.")
    if not isinstance(parsed, dict):
        raise ValidationError("JSON request body must be an object.")
    return parsed


def _parse_query(environ: dict) -> Dict[str, str]:
    """Extracts single-value query parameters from WSGI QUERY_STRING."""
    raw = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    return {k: v[0] for k, v in raw.items() if v}


def _json_response(
    status_code: int,
    payload: Any,
    extra_headers: Optional[List[Tuple[str, str]]] = None
) -> Tuple[int, List[Tuple[str, str]], bytes]:
    body = json.dumps(payload).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    return status_code, headers, body


def _csv_response(filename: str, csv_bytes: bytes) -> Tuple[int, List[Tuple[str, str]], bytes]:
    headers = [
        ("Content-Type", "text/csv; charset=utf-8"),
        ("Content-Disposition", f'attachment; filename="{filename}"'),
        ("Content-Length", str(len(csv_bytes))),
        ("Cache-Control", "no-store"),
    ]
    return 200, headers, csv_bytes


def _serve_csv_export(export_fn: Callable[[str], str], download_name: str):
    """Executes an existing file-based CSV exporter via a temp file and returns HTTP bytes."""
    fd, tmp_path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    try:
        export_fn(tmp_path)
        with open(tmp_path, "rb") as f:
            data = f.read()
        return _csv_response(download_name, data)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


class ParkSmartWebApp:
    """Thread-safe PEP 3333 WSGI application for ParkSmart."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DATABASE_PATH
        self._ensure_initialized()

    def _ensure_initialized(self):
        os.makedirs(Path(self.db_path).resolve().parent, exist_ok=True)
        os.makedirs(LOG_DIR, exist_ok=True)
        conn = get_connection(self.db_path)
        try:
            initialize_database(conn)
            apply_migrations(conn)
            get_or_create_secret_key(conn)
        finally:
            conn.close()

    def __call__(self, environ: dict, start_response: Callable):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/") or "/"

        if path.startswith("/api/"):
            status_code, headers, body = self._handle_api(method, path, environ)
        else:
            status_code, headers, body = self._handle_static(method, path)

        status_text = HTTP_STATUS_TEXT.get(status_code, f"{status_code} Error")
        start_response(status_text, headers)
        return [body]

    # =========================================================================
    # STATIC FRONTEND SERVING
    # =========================================================================
    def _handle_static(self, method: str, path: str) -> Tuple[int, List[Tuple[str, str]], bytes]:
        if method not in ("GET", "HEAD"):
            return _json_response(405, {"error": "Method not allowed"})

        rel = path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]

        if not rel or rel not in ("styles.css", "app.js", "favicon.svg", "index.html"):
            # Single-page app entry fallback
            rel = "index.html"

        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            return _json_response(404, {"error": "Static asset not found"})

        static_mime_map = {
            ".html": "text/html",
            ".css": "text/css",
            ".js": "application/javascript",
            ".svg": "image/svg+xml",
        }
        mime = static_mime_map.get(target.suffix.lower())
        if not mime:
            mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "image/svg+xml"):
            content_type = f"{content_type}; charset=utf-8"

        data = target.read_bytes()
        headers = [
            ("Content-Type", content_type),
            ("Content-Length", str(len(data))),
            ("Cache-Control", "no-cache"),
        ]
        return 200, headers, b"" if method == "HEAD" else data

    # =========================================================================
    # API DISPATCHER
    # =========================================================================
    def _handle_api(self, method: str, path: str, environ: dict) -> Tuple[int, List[Tuple[str, str]], bytes]:
        conn = get_connection(self.db_path)
        try:
            auth_service = AuthService(conn)
            user = resolve_authenticated_user(conn, environ)
            if user:
                auth_service.session.set_user(user)

            return self._dispatch_api(method, path, environ, conn, auth_service, user)
        except ParkSmartError as err:
            status = 400
            for exc_cls, code in ERROR_STATUS_MAP:
                if isinstance(err, exc_cls):
                    status = code
                    break
            return _json_response(
                status,
                {
                    "error": err.message,
                    "detail": str(err),
                    "code": err.code,
                    "field": getattr(err, "field", None),
                },
            )
        except Exception as exc:
            log_error("web.app", "_handle_api", f"Unhandled error on {method} {path}", exc)
            return _json_response(500, {"error": "Internal server error", "code": "ERR_INTERNAL"})
        finally:
            conn.close()

    def _dispatch_api(
        self,
        method: str,
        path: str,
        environ: dict,
        conn,
        auth_service: AuthService,
        user: Optional[User],
    ) -> Tuple[int, List[Tuple[str, str]], bytes]:
        # Public routes
        if method == "GET" and path == "/api/health":
            return _json_response(200, {"status": "ok", "app": APP_NAME, "version": APP_VERSION})

        if method == "GET" and path == "/api/bootstrap":
            return self._api_bootstrap(conn, auth_service, user)

        if method == "POST" and path == "/api/setup":
            return self._api_setup(environ, conn, auth_service)

        if method == "POST" and path == "/api/auth/login":
            return self._api_login(environ, conn, auth_service)

        if method == "POST" and path == "/api/auth/logout":
            return self._api_logout(environ, auth_service)

        # Authenticated routes
        auth_service.require_attendant_or_admin()

        if method == "POST" and path == "/api/auth/change-password":
            return self._api_change_password(environ, auth_service, user)

        if method == "POST" and path == "/api/theme":
            return self._api_theme(environ, conn)

        if method == "GET" and path == "/api/dashboard":
            return self._api_dashboard(conn)

        if method == "GET" and path == "/api/floors":
            return _json_response(200, {"floors": CapacityService(conn).list_floors_with_stats()})

        if method == "GET" and path == "/api/slots":
            return self._api_list_slots(environ, conn)

        if method == "POST" and path == "/api/pricing/preview":
            return self._api_pricing_preview(environ, conn)

        # Attendant-only vehicle entry & exit routes (Admin cannot perform entry/exit)
        if method == "POST" and path == "/api/parking/entry":
            auth_service.require_attendant_only()
            return self._api_parking_entry(environ, conn, user)

        if method == "GET" and path == "/api/parking/active":
            auth_service.require_attendant_only()
            return self._api_parking_active(environ, conn)

        if method == "POST" and path == "/api/parking/exit":
            auth_service.require_attendant_only()
            return self._api_parking_exit(environ, conn, user)

        if method == "GET" and path == "/api/records":
            return self._api_records(environ, conn)

        if method == "GET" and path == "/api/records/export":
            return self._api_records_export(environ, conn)

        m_rec_dl = re.fullmatch(r"/api/records/(\d+)/receipt/download", path)
        if method == "GET" and m_rec_dl:
            return self._api_record_receipt_download(int(m_rec_dl.group(1)), environ, conn)

        m_rec_receipt = re.fullmatch(r"/api/records/(\d+)/receipt", path)
        if method == "GET" and m_rec_receipt:
            receipt = ParkingService(conn).get_receipt_for_record(int(m_rec_receipt.group(1)))
            return _json_response(200, receipt)

        if method == "GET" and path == "/api/bugs":
            return self._api_bugs_list(environ, conn)

        if method == "POST" and path == "/api/bugs":
            return self._api_bugs_create(environ, conn, user)

        if method == "GET" and path == "/api/bugs/export":
            bug_service = BugService(conn)
            return _serve_csv_export(bug_service.export_bugs_to_csv, "parksmart_bugs_q09.csv")

        m_bug_status = re.fullmatch(r"/api/bugs/([^/]+)/status", path)
        if method == "POST" and m_bug_status:
            bug_id = unquote(m_bug_status.group(1))
            return self._api_bug_update_status(bug_id, environ, conn, user)

        # Admin-only routes
        auth_service.require_admin()

        if method == "POST" and path == "/api/floors":
            return self._api_floor_create(environ, conn, user)

        m_floor_update = re.fullmatch(r"/api/floors/(\d+)/update", path)
        if method == "POST" and m_floor_update:
            return self._api_floor_update(int(m_floor_update.group(1)), environ, conn, user)

        m_floor_slots = re.fullmatch(r"/api/floors/(\d+)/slots", path)
        if method == "POST" and m_floor_slots:
            return self._api_floor_add_slots(int(m_floor_slots.group(1)), environ, conn, user)

        m_slot_price = re.fullmatch(r"/api/slots/([^/]+)/pricing", path)
        if method == "POST" and m_slot_price:
            slot_id = unquote(m_slot_price.group(1))
            return self._api_slot_pricing(slot_id, environ, conn, user)

        m_slot_status = re.fullmatch(r"/api/slots/([^/]+)/status", path)
        if method == "POST" and m_slot_status:
            slot_id = unquote(m_slot_status.group(1))
            return self._api_slot_status(slot_id, environ, conn, user)

        if method == "GET" and path == "/api/billing-rules":
            return _json_response(200, PricingService(conn).get_billing_rules())

        if method == "POST" and path == "/api/billing-rules":
            return self._api_billing_rules_update(environ, conn, user)

        if method == "GET" and path == "/api/pricing-history":
            slot_id = _parse_query(environ).get("slot_id")
            history = PricingService(conn).get_pricing_history(slot_id=slot_id or None)
            return _json_response(200, {"history": history})

        if method == "POST" and path == "/api/capacity":
            return self._api_capacity(environ, conn, user)

        if method == "GET" and path == "/api/employees":
            employees = EmployeeService(conn).list_employees_with_stats()
            return _json_response(200, {"employees": employees})

        if method == "POST" and path == "/api/employees":
            return self._api_employees_create(environ, conn, user)

        m_emp_pwd = re.fullmatch(r"/api/employees/(\d+)/reset-password", path)
        if method == "POST" and m_emp_pwd:
            return self._api_employee_reset_password(int(m_emp_pwd.group(1)), environ, conn, user)

        m_emp_status = re.fullmatch(r"/api/employees/(\d+)/status", path)
        if method == "POST" and m_emp_status:
            return self._api_employee_status(int(m_emp_status.group(1)), environ, conn, user)

        if method == "GET" and path == "/api/reports":
            return self._api_reports(conn)

        if method == "GET" and path == "/api/reports/export":
            report_service = ReportService(conn)
            return _serve_csv_export(report_service.export_summary_csv, "parksmart_financial_summary.csv")

        return _json_response(404, {"error": f"Endpoint '{path}' not found.", "code": "ERR_NOT_FOUND"})

    # =========================================================================
    # ROUTE HANDLERS
    # =========================================================================
    def _api_bootstrap(self, conn, auth_service: AuthService, user: Optional[User]):
        settings_repo = SettingsRepository(conn)
        pricing_service = PricingService(conn)
        theme = settings_repo.get("theme", "dark")
        billing_rules = pricing_service.get_billing_rules()
        active_floors = [f for f in CapacityService(conn).list_floors_with_stats() if f.get("is_active")]
        public_floors = [
            {
                "floor_code": f["floor_code"],
                "floor_name": f["floor_name"],
                "floor_number": f["floor_number"],
                "total_slots": f["total_slots"],
                "available_slots": f["available_slots"],
                "occupied_slots": f["occupied_slots"],
            }
            for f in active_floors
        ]
        public_summary = {
            "active_floors": len(public_floors),
            "total_slots": sum(f["total_slots"] for f in public_floors),
            "available_slots": sum(f["available_slots"] for f in public_floors),
            "occupied_slots": sum(f["occupied_slots"] for f in public_floors),
            "grace_period_minutes": billing_rules["grace_period_minutes"],
            "minimum_charge": billing_rules["minimum_charge"],
            "floors": public_floors,
        }
        return _json_response(
            200,
            {
                "app_name": APP_NAME,
                "subtitle": APP_SUBTITLE,
                "version": APP_VERSION,
                "quality_goal": QUALITY_GOAL,
                "currency_symbol": CURRENCY_SYMBOL,
                "slot_categories": SLOT_CATEGORIES,
                "vehicle_types": VEHICLE_TYPES,
                "vehicle_rates": pricing_service.get_all_vehicle_rates(),
                "billing_rules": {
                    "grace_period_minutes": billing_rules["grace_period_minutes"],
                    "minimum_charge": billing_rules["minimum_charge"],
                },
                "public_summary": public_summary,
                "theme": theme if theme in ("dark", "light") else "dark",
                "is_first_run": auth_service.is_first_run(),
                "user": serialize_user(user) if user else None,
            },
        )

    def _api_setup(self, environ: dict, conn, auth_service: AuthService):
        data = _read_json_body(environ)
        password = data.get("password", "")
        confirm = data.get("confirm_password", password)
        if password != confirm:
            raise ValidationError("Passwords do not match.", field="confirm_password")

        admin = auth_service.setup_initial_admin(
            username=data.get("username", ""),
            password=password,
            full_name=data.get("full_name", "System Administrator"),
        )
        secret_key = get_or_create_secret_key(conn)
        token = create_session_token(admin, secret_key)
        cookie_header = build_session_cookie_header(token, environ)
        return _json_response(
            201,
            {"user": serialize_user(admin), "message": "Administrator account created."},
            extra_headers=[("Set-Cookie", cookie_header)],
        )

    def _api_login(self, environ: dict, conn, auth_service: AuthService):
        data = _read_json_body(environ)
        user = auth_service.login(
            username=data.get("username", ""),
            password=data.get("password", ""),
        )
        secret_key = get_or_create_secret_key(conn)
        token = create_session_token(user, secret_key)
        cookie_header = build_session_cookie_header(token, environ)
        return _json_response(
            200,
            {"user": serialize_user(user)},
            extra_headers=[("Set-Cookie", cookie_header)],
        )

    def _api_logout(self, environ: dict, auth_service: AuthService):
        auth_service.logout()
        cookie_header = build_session_cookie_header("", environ, max_age=0)
        return _json_response(
            200,
            {"message": "Logged out successfully."},
            extra_headers=[("Set-Cookie", cookie_header)],
        )

    def _api_change_password(self, environ: dict, auth_service: AuthService, user: User):
        data = _read_json_body(environ)
        new_pwd = data.get("new_password", "")
        confirm_pwd = data.get("confirm_password", new_pwd)
        if new_pwd != confirm_pwd:
            raise ValidationError("New passwords do not match.", field="confirm_password")
        auth_service.change_password(
            user_id=user.user_id,
            current_password=data.get("current_password", ""),
            new_password=new_pwd,
        )
        return _json_response(200, {"message": "Password updated successfully."})

    def _api_theme(self, environ: dict, conn):
        data = _read_json_body(environ)
        theme = str(data.get("theme", "dark")).lower()
        if theme not in ("dark", "light"):
            raise ValidationError("Theme must be 'dark' or 'light'.", field="theme")
        SettingsRepository(conn).set("theme", theme, "User preferred interface theme")
        conn.commit()
        return _json_response(200, {"theme": theme})

    def _api_dashboard(self, conn):
        metrics = ParkingService(conn).get_dashboard_metrics()
        metrics["recent_records"] = [serialize_record(r) for r in metrics["recent_records"]]
        return _json_response(200, metrics)

    def _api_list_slots(self, environ: dict, conn):
        query = _parse_query(environ)
        floor_id_raw = query.get("floor_id", "All")
        cat_filter = query.get("category", "All")
        status_filter = query.get("status", "All")
        floor_id_val = None
        if floor_id_raw not in ("All", "", None):
            try:
                floor_id_val = int(floor_id_raw)
            except ValueError:
                floor_id_val = None

        slot_repo = SlotRepository(conn)
        all_slots = slot_repo.list_all(floor_id=floor_id_val)
        counts = slot_repo.count_by_status()
        cap_service = CapacityService(conn)
        capacity = cap_service.get_current_capacity()
        floors = cap_service.list_floors_with_stats()

        slots_out = []
        for s in all_slots:
            if cat_filter != "All" and s.category != cat_filter:
                continue
            if status_filter != "All" and s.status != status_filter:
                continue
            slots_out.append(asdict(s))

        return _json_response(
            200,
            {
                "slots": slots_out,
                "floors": floors,
                "counts": counts,
                "capacity": capacity,
            },
        )

    def _api_pricing_preview(self, environ: dict, conn):
        data = _read_json_body(environ)
        slot_id = str(data.get("slot_id", "")).strip()
        vehicle_type = str(data.get("vehicle_type", "Car")).strip()
        pricing = PricingService(conn)
        if slot_id:
            pricing.get_slot_rate(slot_id)  # Ensure slot exists
        hourly_rate = pricing.get_vehicle_hourly_rate(vehicle_type)
        return _json_response(
            200,
            {
                "slot_id": slot_id,
                "vehicle_type": vehicle_type,
                "base_rate": hourly_rate,
                "multiplier": 1.0,
                "effective_rate": hourly_rate,
            },
        )

    def _api_slot_pricing(self, slot_id: str, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        if data.get("new_rate") is not None:
            PricingService(conn).update_slot_pricing(
                slot_id=slot_id,
                new_rate=data.get("new_rate"),
                category=data.get("category") or "General",
                changed_by_user_id=user.user_id,
                username=user.username,
                reason=str(data.get("reason") or "Manual update by admin").strip(),
            )
        new_status = data.get("status")
        if new_status:
            cur_slot = SlotRepository(conn).get_by_id(slot_id)
            if cur_slot and cur_slot.status != "Occupied" and new_status != cur_slot.status:
                CapacityService(conn).update_slot_status(
                    slot_id=slot_id,
                    new_status=new_status,
                    admin_user_id=user.user_id,
                    username=user.username,
                )
        return _json_response(200, {"message": f"Slot {slot_id} updated."})

    def _api_slot_status(self, slot_id: str, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        res = CapacityService(conn).update_slot_status(
            slot_id=slot_id,
            new_status=data.get("status", ""),
            admin_user_id=user.user_id,
            username=user.username,
        )
        return _json_response(200, res)

    def _api_floor_create(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        res = CapacityService(conn).add_floor(
            floor_code=data.get("floor_code", ""),
            floor_name=data.get("floor_name", ""),
            floor_number=data.get("floor_number"),
            initial_slots=data.get("initial_slots", 0),
            category=data.get("category") or "General",
            hourly_rate=data.get("hourly_rate"),
            description=data.get("description"),
            admin_user_id=user.user_id,
            username=user.username,
        )
        return _json_response(
            201,
            {
                "floor": asdict(res["floor"]),
                "added_slot_ids": res["added_slot_ids"],
                "message": res["message"],
            },
        )

    def _api_floor_update(self, floor_id: int, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        res = CapacityService(conn).update_floor(
            floor_id=floor_id,
            floor_name=data.get("floor_name", ""),
            description=data.get("description"),
            is_active=bool(data.get("is_active", True)),
            admin_user_id=user.user_id,
            username=user.username,
        )
        return _json_response(200, res)

    def _api_floor_add_slots(self, floor_id: int, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        res = CapacityService(conn).add_slots_to_floor(
            floor_id=floor_id,
            count=data.get("count"),
            category=data.get("category") or "General",
            hourly_rate=data.get("hourly_rate"),
            admin_user_id=user.user_id,
            username=user.username,
        )
        return _json_response(201, res)

    def _api_billing_rules_update(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        updated = PricingService(conn).update_billing_rules(
            grace_period_minutes=data.get("grace_period_minutes"),
            minimum_charge=data.get("minimum_charge"),
            vehicle_rates=data.get("vehicle_rates"),
            multipliers=data.get("multipliers"),
            admin_user_id=user.user_id,
            username=user.username,
        )
        return _json_response(200, {"rules": updated, "message": "Billing functions updated."})

    def _api_capacity(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        res = CapacityService(conn).update_capacity(
            new_capacity=data.get("capacity"),
            admin_user_id=user.user_id,
            username=user.username,
        )
        return _json_response(200, res)

    def _api_parking_entry(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        rec = ParkingService(conn).register_entry(
            vehicle_number=data.get("vehicle_number", ""),
            vehicle_type=data.get("vehicle_type", ""),
            slot_id=data.get("slot_id", ""),
            user_id=user.user_id,
            username=user.username,
            customer_name=data.get("customer_name"),
            customer_phone=data.get("customer_phone"),
        )
        return _json_response(
            201,
            {
                "record": serialize_record(rec),
                "message": f"Vehicle {rec.vehicle_number} assigned to slot {rec.slot_id}.",
            },
        )

    def _api_parking_active(self, environ: dict, conn):
        q = _parse_query(environ).get("q", "").strip()
        if not q:
            raise ValidationError("Search query 'q' cannot be empty.", field="q")
        parking = ParkingService(conn)
        rec = parking.search_active_vehicle(q)
        if not rec:
            return _json_response(200, {"found": False, "record": None})
        summary = parking.prepare_exit_summary(rec.record_id)
        return _json_response(
            200,
            {
                "found": True,
                "record": serialize_record(summary["record"]),
                "duration_minutes": summary["duration_minutes"],
                "duration_formatted": summary["duration_formatted"],
                "bill": summary["bill"],
            },
        )

    def _api_parking_exit(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        record_id = data.get("record_id")
        try:
            record_id_int = int(record_id)
        except (TypeError, ValueError):
            raise ValidationError("Valid record_id is required.", field="record_id")

        payment_status = str(data.get("payment_status") or "Paid")
        if payment_status not in ("Paid", "Waived"):
            raise ValidationError("Payment status must be 'Paid' or 'Waived'.", field="payment_status")

        result = ParkingService(conn).process_exit(
            record_id=record_id_int,
            user_id=user.user_id,
            username=user.username,
            payment_status=payment_status,
            notes=data.get("notes"),
        )
        return _json_response(200, result)

    def _api_records(self, environ: dict, conn):
        query = _parse_query(environ)
        status_filter = query.get("status", "all")
        vehicle_search = query.get("vehicle", "")
        slot_search = query.get("slot", "")
        try:
            limit = min(1000, max(1, int(query.get("limit", "250"))))
        except ValueError:
            limit = 250

        records = ParkingRecordRepository(conn).list_records(
            status_filter=status_filter,
            vehicle_search=vehicle_search,
            slot_search=slot_search,
            limit=limit,
        )
        return _json_response(200, {"records": [serialize_record(r) for r in records]})

    def _api_records_export(self, environ: dict, conn):
        query = _parse_query(environ)
        status_filter = query.get("status", "all")
        vehicle_search = query.get("vehicle", "")
        parking = ParkingService(conn)
        return _serve_csv_export(
            lambda path: parking.export_records_to_csv(
                filepath=path,
                status_filter=status_filter,
                vehicle_search=vehicle_search,
            ),
            "parksmart_records.csv",
        )

    def _api_record_receipt_download(self, record_id: int, environ: dict, conn):
        query = _parse_query(environ)
        auto_print = query.get("print") == "1"
        parking = ParkingService(conn)
        receipt = parking.get_receipt_for_record(record_id)
        html_bytes = parking.generate_receipt_html(receipt, auto_print=auto_print).encode("utf-8")
        disp = "inline" if auto_print else f'attachment; filename="{receipt["receipt_number"]}.html"'
        headers = [
            ("Content-Type", "text/html; charset=utf-8"),
            ("Content-Disposition", disp),
            ("Content-Length", str(len(html_bytes))),
            ("Cache-Control", "no-store"),
        ]
        return 200, headers, html_bytes

    def _api_bugs_list(self, environ: dict, conn):
        query = _parse_query(environ)
        status_filter = query.get("status", "All")
        severity_filter = query.get("severity", "All")
        bug_service = BugService(conn)
        bugs = [asdict(b) for b in bug_service.list_bugs(status_filter, severity_filter)]
        stats = bug_service.get_statistics()
        return _json_response(200, {"bugs": bugs, "statistics": stats})

    def _api_bugs_create(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        bug = BugService(conn).create_bug(
            title=data.get("title", ""),
            description=data.get("description", ""),
            severity=data.get("severity", "Medium"),
            priority=data.get("priority", "Medium"),
            reported_by_user_id=user.user_id,
            reporter_username=user.username,
            steps_to_reproduce=data.get("steps_to_reproduce"),
            expected_result=data.get("expected_result"),
            actual_result=data.get("actual_result"),
        )
        return _json_response(201, {"bug": asdict(bug), "message": f"Defect {bug.bug_id} logged."})

    def _api_bug_update_status(self, bug_id: str, environ: dict, conn, user: User):
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM bug_reports WHERE bug_id = ?;", (bug_id,))
        if not cur.fetchone():
            raise ValidationError(f"Defect '{bug_id}' not found.")
        data = _read_json_body(environ)
        BugService(conn).update_status(
            bug_id=bug_id,
            new_status=data.get("status", ""),
            user_id=user.user_id,
            username=user.username,
            resolution_notes=data.get("resolution_notes"),
        )
        return _json_response(200, {"message": f"Defect {bug_id} updated."})

    def _api_employees_create(self, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        emp = EmployeeService(conn).create_employee(
            username=data.get("username", ""),
            password=data.get("password", ""),
            full_name=data.get("full_name", ""),
            role_name=data.get("role_name", "Attendant"),
            admin_user_id=user.user_id,
            admin_username=user.username,
        )
        return _json_response(
            201,
            {"employee": serialize_user(emp), "message": f"Employee '{emp.username}' created."},
        )

    def _api_employee_reset_password(self, target_user_id: int, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        EmployeeService(conn).reset_password(
            user_id=target_user_id,
            new_password=data.get("new_password", ""),
            admin_user_id=user.user_id,
            admin_username=user.username,
        )
        return _json_response(200, {"message": "Employee password reset successfully."})

    def _api_employee_status(self, target_user_id: int, environ: dict, conn, user: User):
        data = _read_json_body(environ)
        is_active = bool(data.get("is_active"))
        EmployeeService(conn).toggle_status(
            user_id=target_user_id,
            is_active=is_active,
            admin_user_id=user.user_id,
            admin_username=user.username,
        )
        state = "activated" if is_active else "deactivated"
        return _json_response(200, {"message": f"Account {state} successfully."})

    def _api_reports(self, conn):
        report_service = ReportService(conn)
        financial = report_service.get_financial_summary()
        daily_trend = report_service.get_daily_revenue_trend(days=7)
        raw_dist = report_service.get_vehicle_type_distribution()
        vehicle_distribution = [
            {"type": vtype, "count": cnt, "color": color}
            for vtype, (cnt, color) in raw_dist.items()
        ]
        top_slots = report_service.get_most_used_slots(limit=8)
        floor_utilization = report_service.get_floor_utilization()
        return _json_response(
            200,
            {
                "financial": financial,
                "daily_trend": daily_trend,
                "vehicle_distribution": vehicle_distribution,
                "top_slots": top_slots,
                "floor_utilization": floor_utilization,
            },
        )


def create_app(db_path: Optional[str] = None) -> ParkSmartWebApp:
    """Factory function returning a configured WSGI application."""
    return ParkSmartWebApp(db_path=db_path)
