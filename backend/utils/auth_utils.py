import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any, Callable

from flask import g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db import db_session, parse_json_col, row_to_dict, utc_now_iso

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
COMMON_WEAK_PASSWORDS = {
    "password",
    "password123",
    "12345678",
    "123456789",
    "qwerty123",
    "admin123",
    "nexora123",
    "welcome123",
    "letmein123",
}


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(normalize_email(email)))


def validate_password_strength(password: str, email: str = "") -> dict[str, Any]:
    pwd = password or ""
    local_part = normalize_email(email).split("@")[0] if "@" in email else ""
    checks = {
        "min_length": len(pwd) >= 8,
        "has_upper": bool(re.search(r"[A-Z]", pwd)),
        "has_lower": bool(re.search(r"[a-z]", pwd)),
        "has_digit": bool(re.search(r"\d", pwd)),
        "has_special": bool(re.search(r"[^A-Za-z0-9]", pwd)),
        "not_common": pwd.lower() not in COMMON_WEAK_PASSWORDS
        and (not local_part or len(local_part) < 3 or local_part not in pwd.lower()),
    }
    errors: list[str] = []
    if not checks["min_length"]:
        errors.append("Password must be at least 8 characters long.")
    if not checks["has_upper"]:
        errors.append("Include at least one uppercase letter (A-Z).")
    if not checks["has_lower"]:
        errors.append("Include at least one lowercase letter (a-z).")
    if not checks["has_digit"]:
        errors.append("Include at least one number (0-9).")
    if not checks["has_special"]:
        errors.append("Include at least one special character (!@#$%^&*).")
    if not checks["not_common"]:
        errors.append("Avoid common passwords or parts of your email address.")

    passed = sum(1 for v in checks.values() if v)
    score = int(round((passed / len(checks)) * 100))
    if len(pwd) >= 12 and passed == len(checks):
        label = "Very Strong"
    elif passed == len(checks):
        label = "Strong"
    elif passed >= 4:
        label = "Fair"
    else:
        label = "Weak"

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "checks": checks,
        "score": score,
        "label": label,
    }


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256:600000")


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_auth_token(user_id: int, email: str, remember: bool = False) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    ttl = (
        timedelta(days=Config.TOKEN_TTL_REMEMBER_DAYS)
        if remember
        else timedelta(hours=Config.TOKEN_TTL_HOURS)
    )
    expires = now + ttl
    jti = secrets.token_urlsafe(24)

    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": user_id,
                "email": email,
                "jti": jti,
                "iat": int(now.timestamp()),
                "exp": int(expires.timestamp()),
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(Config.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header}.{payload}.{_b64url_encode(sig)}"

    with db_session() as conn:
        conn.execute(
            "INSERT INTO sessions (jti, user_id, expires_at, revoked, created_at) VALUES (?, ?, ?, 0, ?)",
            (jti, user_id, expires.isoformat(), utc_now_iso()),
        )
    return token, expires.isoformat()


def decode_and_verify_token(token: str) -> dict[str, Any] | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(
            Config.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None

        jti = payload.get("jti")
        with db_session() as conn:
            row = conn.execute(
                "SELECT jti, user_id, expires_at, revoked FROM sessions WHERE jti = ?",
                (jti,),
            ).fetchone()
            if not row or row["revoked"]:
                return None
            if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
                return None
        return payload
    except Exception:
        return None


def revoke_token(token: str) -> None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return
        payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
        jti = payload.get("jti")
        if jti:
            with db_session() as conn:
                conn.execute("UPDATE sessions SET revoked = 1 WHERE jti = ?", (jti,))
    except Exception:
        pass


def serialize_user(row: Any) -> dict[str, Any]:
    d = row_to_dict(row) or {}
    return {
        "id": d.get("id"),
        "full_name": d.get("full_name"),
        "email": d.get("email"),
        "auth_provider": d.get("auth_provider", "local"),
        "avatar_url": d.get("avatar_url"),
        "current_role": d.get("current_role", ""),
        "target_role": d.get("target_role", ""),
        "location": d.get("location", ""),
        "experience_years": d.get("experience_years", 3),
        "plan": d.get("plan", "Pro Trial"),
        "bio": d.get("bio", ""),
        "preferences": parse_json_col(d.get("preferences_json"), {
            "weekly_digest": True,
            "job_alerts": True,
            "course_notifications": True,
        }),
        "created_at": d.get("created_at"),
        "last_login_at": d.get("last_login_at"),
    }


def check_rate_limit(key: str) -> tuple[bool, int]:
    now = datetime.now(timezone.utc)
    with db_session() as conn:
        row = conn.execute(
            "SELECT attempts, locked_until FROM login_attempts WHERE key = ?",
            (key,),
        ).fetchone()
        if not row or not row["locked_until"]:
            return False, 0
        locked_until = datetime.fromisoformat(row["locked_until"])
        if locked_until > now:
            remaining = int((locked_until - now).total_seconds()) + 1
            return True, remaining
        conn.execute("DELETE FROM login_attempts WHERE key = ?", (key,))
        return False, 0


def record_failed_attempt(key: str, max_attempts: int = 5, lock_seconds: int = 60) -> int:
    now = datetime.now(timezone.utc)
    with db_session() as conn:
        row = conn.execute(
            "SELECT attempts FROM login_attempts WHERE key = ?",
            (key,),
        ).fetchone()
        attempts = (row["attempts"] if row else 0) + 1
        locked_until = (
            (now + timedelta(seconds=lock_seconds)).isoformat()
            if attempts >= max_attempts
            else None
        )
        conn.execute(
            """
            INSERT INTO login_attempts (key, attempts, locked_until, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
              attempts = excluded.attempts,
              locked_until = excluded.locked_until,
              updated_at = excluded.updated_at
            """,
            (key, attempts, locked_until, now.isoformat()),
        )
        return max(0, max_attempts - attempts)


def clear_failed_attempts(key: str) -> None:
    with db_session() as conn:
        conn.execute("DELETE FROM login_attempts WHERE key = ?", (key,))


def extract_bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:].strip()
    return request.args.get("token")


def auth_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        token = extract_bearer_token()
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        payload = decode_and_verify_token(token)
        if not payload:
            return jsonify({"error": "Invalid or expired session token."}), 401
        with db_session() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE id = ?",
                (payload["sub"],),
            ).fetchone()
        if not user:
            return jsonify({"error": "User account not found."}), 401
        g.current_user = serialize_user(user)
        g.current_token = token
        return fn(*args, **kwargs)

    return wrapper
