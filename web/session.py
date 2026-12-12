"""
ParkSmart — Signed HTTP Cookie Session Manager
==============================================
Provides stateless-verifiable, HMAC-SHA256 signed HttpOnly session cookies
backed by live SQLite user active-status checks on every request.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from http.cookies import SimpleCookie
from typing import Optional

from database.repositories import SettingsRepository, UserRepository
from models.user import User

SESSION_COOKIE_NAME = "parksmart_session"
SESSION_TTL_SECONDS = 12 * 60 * 60  # 12 hours
_SECRET_SETTINGS_KEY = "web_secret_key"


def get_or_create_secret_key(conn) -> bytes:
    """Returns signing key from env var or persists a random secret in SQLite."""
    env_secret = os.environ.get("PARKSMART_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")

    settings_repo = SettingsRepository(conn)
    stored = settings_repo.get(_SECRET_SETTINGS_KEY, "")
    if not stored:
        stored = secrets.token_hex(32)
        settings_repo.set(
            _SECRET_SETTINGS_KEY,
            stored,
            "HMAC secret key for signing web session cookies"
        )
        conn.commit()
    return stored.encode("utf-8")


def _b64_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


def create_session_token(user: User, secret_key: bytes, ttl: int = SESSION_TTL_SECONDS) -> str:
    """Creates a signed token containing user_id and expiration timestamp."""
    payload = {
        "uid": user.user_id,
        "exp": int(time.time()) + ttl,
    }
    encoded_payload = _b64_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signature = hmac.new(
        secret_key, encoded_payload.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{encoded_payload}.{_b64_encode(signature)}"


def verify_session_token(token: str, secret_key: bytes) -> Optional[int]:
    """Verifies signature and expiration, returning user_id or None."""
    if not token or "." not in token:
        return None
    try:
        encoded_payload, encoded_sig = token.split(".", 1)
        expected_sig = hmac.new(
            secret_key, encoded_payload.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64_decode(encoded_sig)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None

        payload = json.loads(_b64_decode(encoded_payload).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        uid = payload.get("uid")
        return int(uid) if uid is not None else None
    except Exception:
        return None


def extract_cookie_token(cookie_header: str) -> Optional[str]:
    """Parses the session cookie value from an HTTP Cookie header."""
    if not cookie_header:
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(cookie_header)
    except Exception:
        return None
    morsel = cookie.get(SESSION_COOKIE_NAME)
    return morsel.value if morsel else None


def resolve_authenticated_user(conn, environ: dict) -> Optional[User]:
    """Resolves the active User for the incoming WSGI request, or None."""
    token = extract_cookie_token(environ.get("HTTP_COOKIE", ""))
    if not token:
        return None
    secret_key = get_or_create_secret_key(conn)
    user_id = verify_session_token(token, secret_key)
    if user_id is None:
        return None

    user = UserRepository(conn).get_by_id(user_id)
    if not user or not user.is_active:
        return None
    return user


def build_session_cookie_header(
    token: str,
    environ: dict,
    max_age: int = SESSION_TTL_SECONDS
) -> str:
    """Formats a Set-Cookie header value with HttpOnly and SameSite=Lax."""
    is_https = (
        environ.get("wsgi.url_scheme") == "https"
        or environ.get("HTTP_X_FORWARDED_PROTO", "").lower() == "https"
    )
    parts = [
        f"{SESSION_COOKIE_NAME}={token}",
        "Path=/",
        f"Max-Age={max_age}",
        "HttpOnly",
        "SameSite=Lax",
    ]
    if is_https:
        parts.append("Secure")
    return "; ".join(parts)
