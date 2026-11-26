import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import requests
from flask import Blueprint, g, jsonify, request

from config import Config
from db import db_session, parse_json_col, utc_now_iso
from seed import provision_user_workspace
from utils.auth_utils import (
    auth_required,
    check_rate_limit,
    clear_failed_attempts,
    create_auth_token,
    hash_password,
    is_valid_email,
    normalize_email,
    record_failed_attempt,
    revoke_token,
    serialize_user,
    validate_password_strength,
    verify_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/password-strength", methods=["POST"])
def check_password_strength() -> Any:
    data = request.get_json(silent=True) or {}
    res = validate_password_strength(data.get("password", ""), data.get("email", ""))
    return jsonify(res), 200


@auth_bp.route("/register", methods=["POST"])
def register() -> Any:
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or data.get("name") or "").strip()
    email = normalize_email(data.get("email", ""))
    password = data.get("password", "")
    target_role = (data.get("target_role") or "Senior Product Designer").strip()
    current_role = (data.get("current_role") or "Specialist").strip()
    remember = bool(data.get("remember", True))

    if len(full_name) < 2:
        return jsonify({"error": "Please enter your full name (at least 2 characters)."}), 400
    if not is_valid_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    strength = validate_password_strength(password, email)
    if not strength["valid"]:
        return jsonify({"error": strength["errors"][0], "details": strength}), 400

    now = utc_now_iso()
    with db_session() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"error": "An account with this email already exists. Please sign in."}), 409

        cur = conn.execute(
            """
            INSERT INTO users (
                full_name, email, password_hash, auth_provider, current_role,
                target_role, location, experience_years, plan, bio, preferences_json,
                created_at, last_login_at
            ) VALUES (?, ?, ?, 'local', ?, ?, 'Remote', 3.0, 'Pro Trial', '', ?, ?, ?)
            """,
            (
                full_name,
                email,
                hash_password(password),
                current_role,
                target_role,
                json.dumps({"weekly_digest": True, "job_alerts": True, "course_notifications": True}),
                now,
                now,
            ),
        )
        user_id = cur.lastrowid
        provision_user_workspace(
            conn,
            user_id,
            full_name,
            email,
            target_role=target_role,
            current_role=current_role,
            experience_years=3.0,
        )
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    token, expires_at = create_auth_token(user_row["id"], email, remember=remember)
    return jsonify({
        "token": token,
        "expires_at": expires_at,
        "user": serialize_user(user_row),
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login() -> Any:
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email", ""))
    password = data.get("password", "")
    remember = bool(data.get("remember", False))

    if not is_valid_email(email) or not password:
        return jsonify({"error": "Please provide both a valid email and password."}), 400

    rate_key = f"{email}|{request.remote_addr or 'local'}"
    blocked, retry_after = check_rate_limit(rate_key)
    if blocked:
        return jsonify({
            "error": f"Too many failed sign-in attempts. Please try again in {retry_after} seconds.",
            "retry_after": retry_after,
        }), 429

    failed_reason = None
    with db_session() as conn:
        user_row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user_row:
            failed_reason = "invalid"
        elif user_row["auth_provider"] == "google" and not user_row["password_hash"]:
            return jsonify({
                "error": "This account uses Google Sign-In. Click 'Continue with Google' or reset your password to add one.",
            }), 400
        elif not verify_password(password, user_row["password_hash"]):
            failed_reason = "invalid"
        else:
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utc_now_iso(), user_row["id"]))
            refreshed = conn.execute("SELECT * FROM users WHERE id = ?", (user_row["id"],)).fetchone()

    if failed_reason == "invalid":
        remaining = record_failed_attempt(rate_key)
        return jsonify({
            "error": f"Invalid email or password. ({remaining} attempt(s) remaining before temporary lockout.)",
        }), 401

    clear_failed_attempts(rate_key)
    token, expires_at = create_auth_token(refreshed["id"], email, remember=remember)
    return jsonify({
        "token": token,
        "expires_at": expires_at,
        "user": serialize_user(refreshed),
    }), 200


@auth_bp.route("/google", methods=["POST"])
def google_login() -> Any:
    data = request.get_json(silent=True) or {}
    id_token = (data.get("id_token") or "").strip()
    profile = data.get("google_profile") or {}
    remember = bool(data.get("remember", True))

    verified_email = ""
    verified_name = ""
    google_sub = ""
    avatar_url = ""

    if id_token:
        # Verify real Google Identity Services ID token
        try:
            resp = requests.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token},
                timeout=6,
            )
            if resp.status_code != 200:
                return jsonify({"error": "Google token verification failed."}), 401
            info = resp.json()
            if Config.GOOGLE_CLIENT_ID and info.get("aud") != Config.GOOGLE_CLIENT_ID:
                return jsonify({"error": "Google Client ID mismatch."}), 401
            verified_email = normalize_email(info.get("email", ""))
            verified_name = (info.get("name") or "").strip()
            google_sub = info.get("sub", "")
            avatar_url = info.get("picture", "")
        except requests.RequestException:
            return jsonify({"error": "Unable to reach Google verification service."}), 502
    elif profile:
        # Local Google Account Picker OAuth flow
        verified_email = normalize_email(profile.get("email", ""))
        verified_name = (profile.get("name") or "").strip()
        google_sub = (profile.get("sub") or f"google-{secrets.token_hex(8)}").strip()
        avatar_url = (profile.get("picture") or "").strip()
    else:
        return jsonify({"error": "Google sign-in credentials are required."}), 400

    if not is_valid_email(verified_email) or len(verified_name) < 2:
        return jsonify({"error": "Valid Google account name and email are required."}), 400

    now = utc_now_iso()
    with db_session() as conn:
        user_row = conn.execute("SELECT * FROM users WHERE email = ?", (verified_email,)).fetchone()
        if user_row:
            conn.execute(
                """
                UPDATE users
                SET full_name = ?,
                    google_sub = COALESCE(NULLIF(google_sub, ''), ?),
                    avatar_url = COALESCE(NULLIF(?, ''), avatar_url),
                    last_login_at = ?
                WHERE id = ?
                """,
                (verified_name, google_sub, avatar_url, now, user_row["id"]),
            )
            user_id = user_row["id"]
        else:
            target_role = (data.get("target_role") or "Senior Product Designer").strip()
            cur = conn.execute(
                """
                INSERT INTO users (
                    full_name, email, password_hash, auth_provider, google_sub, avatar_url,
                    current_role, target_role, location, experience_years, plan, bio,
                    preferences_json, created_at, last_login_at
                ) VALUES (?, ?, NULL, 'google', ?, ?, 'Product Specialist', ?, 'Remote', 4.0, 'Pro Trial', '', ?, ?, ?)
                """,
                (
                    verified_name,
                    verified_email,
                    google_sub,
                    avatar_url,
                    target_role,
                    json.dumps({"weekly_digest": True, "job_alerts": True, "course_notifications": True}),
                    now,
                    now,
                ),
            )
            user_id = cur.lastrowid
            provision_user_workspace(
                conn,
                user_id,
                verified_name,
                verified_email,
                target_role=target_role,
                current_role="Product Specialist",
                experience_years=4.0,
            )
        refreshed = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    token, expires_at = create_auth_token(refreshed["id"], verified_email, remember=remember)
    return jsonify({
        "token": token,
        "expires_at": expires_at,
        "user": serialize_user(refreshed),
        "google_config_enabled": bool(Config.GOOGLE_CLIENT_ID),
    }), 200


@auth_bp.route("/demo", methods=["POST"])
def demo_login() -> Any:
    with db_session() as conn:
        user_row = conn.execute("SELECT * FROM users WHERE email = 'alex.morgan@nexora.ai'").fetchone()
        if not user_row:
            return jsonify({"error": "Demo account not initialized."}), 404
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utc_now_iso(), user_row["id"]))
        refreshed = conn.execute("SELECT * FROM users WHERE id = ?", (user_row["id"],)).fetchone()

    token, expires_at = create_auth_token(refreshed["id"], refreshed["email"], remember=True)
    return jsonify({
        "token": token,
        "expires_at": expires_at,
        "user": serialize_user(refreshed),
    }), 200


@auth_bp.route("/me", methods=["GET"])
@auth_required
def me() -> Any:
    return jsonify({"user": g.current_user}), 200


@auth_bp.route("/logout", methods=["POST"])
@auth_required
def logout() -> Any:
    revoke_token(g.current_token)
    return jsonify({"ok": True}), 200


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password() -> Any:
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email", ""))
    if not is_valid_email(email):
        return jsonify({"error": "Enter a valid email address."}), 400

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
    now = utc_now_iso()

    with db_session() as conn:
        user_row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not user_row:
            return jsonify({"message": "If this email exists, a 6-digit verification code has been generated."}), 200
        conn.execute(
            "INSERT INTO password_resets (user_id, email, code_hash, expires_at, used, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            (user_row["id"], email, hash_password(code), expires, now),
        )

    return jsonify({
        "message": "A 6-digit reset verification code has been generated (valid for 15 minutes).",
        "dev_reset_code": code,
    }), 200


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password() -> Any:
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email", ""))
    code = (data.get("code") or "").strip()
    new_password = data.get("new_password", "")

    if not is_valid_email(email) or not code:
        return jsonify({"error": "Email and 6-digit verification code are required."}), 400

    strength = validate_password_strength(new_password, email)
    if not strength["valid"]:
        return jsonify({"error": strength["errors"][0], "details": strength}), 400

    now = datetime.now(timezone.utc)
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT * FROM password_resets
            WHERE email = ? AND used = 0
            ORDER BY id DESC LIMIT 1
            """,
            (email,),
        ).fetchone()
        if not row or datetime.fromisoformat(row["expires_at"]) < now or not verify_password(code, row["code_hash"]):
            return jsonify({"error": "Invalid or expired reset code."}), 400

        conn.execute(
            "UPDATE users SET password_hash = ?, auth_provider = CASE WHEN auth_provider = 'google' THEN 'local' ELSE auth_provider END WHERE id = ?",
            (hash_password(new_password), row["user_id"]),
        )
        conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))

    clear_failed_attempts(f"{email}|{request.remote_addr or 'local'}")
    return jsonify({"message": "Password reset successfully. You can now sign in with your new password."}), 200


@auth_bp.route("/change-password", methods=["POST"])
@auth_required
def change_password() -> Any:
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")
    user_id = g.current_user["id"]

    with db_session() as conn:
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if user_row["password_hash"] and not verify_password(current_password, user_row["password_hash"]):
            return jsonify({"error": "Current password is incorrect."}), 400

        strength = validate_password_strength(new_password, user_row["email"])
        if not strength["valid"]:
            return jsonify({"error": strength["errors"][0], "details": strength}), 400

        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))

    return jsonify({"message": "Password updated successfully."}), 200


@auth_bp.route("/profile", methods=["PATCH"])
@auth_required
def update_profile() -> Any:
    data = request.get_json(silent=True) or {}
    user_id = g.current_user["id"]

    with db_session() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        existing_prefs = parse_json_col(row["preferences_json"], {})
        prefs = data.get("preferences")
        merged_prefs = {**existing_prefs, **prefs} if isinstance(prefs, dict) else existing_prefs

        full_name = (data.get("full_name") or row["full_name"]).strip()
        if len(full_name) < 2:
            return jsonify({"error": "Full name must be at least 2 characters."}), 400

        current_role = (data.get("current_role") if data.get("current_role") is not None else row["current_role"]).strip()
        target_role = (data.get("target_role") if data.get("target_role") is not None else row["target_role"]).strip()
        location = (data.get("location") if data.get("location") is not None else row["location"]).strip()
        bio = (data.get("bio") if data.get("bio") is not None else row["bio"]).strip()
        exp_years = float(data.get("experience_years") if data.get("experience_years") is not None else row["experience_years"])

        conn.execute(
            """
            UPDATE users
            SET full_name = ?, current_role = ?, target_role = ?, location = ?,
                experience_years = ?, bio = ?, preferences_json = ?
            WHERE id = ?
            """,
            (full_name, current_role, target_role, location, exp_years, bio, json.dumps(merged_prefs), user_id),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    return jsonify({"user": serialize_user(updated)}), 200
