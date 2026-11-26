from typing import Any

from flask import Blueprint, g, jsonify

from db import db_session, parse_json_col, utc_now_iso
from nlp.enhancer import compute_skill_gaps
from routes.resumes import _serialize_resume
from utils.auth_utils import auth_required

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


def _serialize_notification(row: Any) -> dict[str, Any]:
    d = dict(row)
    course = None
    if d.get("course_id") and d.get("c_title"):
        course = {
            "id": d["course_id"],
            "slug": d["c_slug"],
            "title": d["c_title"],
            "provider": d["c_provider"],
            "instructor": d["c_instructor"],
            "category": d["c_category"],
            "skill_tags": parse_json_col(d["c_skill_tags_json"], []),
            "level": d["c_level"],
            "duration": d["c_duration"],
            "price_usd": d["c_price_usd"],
            "sale_price_usd": d["c_sale_price_usd"],
            "rating": d["c_rating"],
            "students_count": d["c_students_count"],
            "url": d["c_url"],
            "description": d["c_description"],
        }
    return {
        "id": d["id"],
        "category": d["category"],
        "title": d["title"],
        "message": d["message"],
        "skill_tag": d["skill_tag"],
        "cta_label": d["cta_label"],
        "cta_url": d["cta_url"],
        "is_read": bool(d["is_read"]),
        "created_at": d["created_at"],
        "course": course,
    }


@notifications_bp.route("", methods=["GET"])
@auth_required
def list_notifications() -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT n.*,
                   c.slug AS c_slug, c.title AS c_title, c.provider AS c_provider,
                   c.instructor AS c_instructor, c.category AS c_category,
                   c.skill_tags_json AS c_skill_tags_json, c.level AS c_level,
                   c.duration AS c_duration, c.price_usd AS c_price_usd,
                   c.sale_price_usd AS c_sale_price_usd, c.rating AS c_rating,
                   c.students_count AS c_students_count, c.url AS c_url,
                   c.description AS c_description
            FROM notifications n
            LEFT JOIN courses c ON n.course_id = c.id
            WHERE n.user_id = ?
            ORDER BY n.is_read ASC, n.created_at DESC, n.id DESC
            """,
            (user_id,),
        ).fetchall()

    items = [_serialize_notification(r) for r in rows]
    unread_count = sum(1 for item in items if not item["is_read"])
    return jsonify({"notifications": items, "unread_count": unread_count}), 200


@notifications_bp.route("/<int:notif_id>/read", methods=["PATCH"])
@auth_required
def mark_read(notif_id: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        res = conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
            (notif_id, user_id),
        )
        if res.rowcount == 0:
            return jsonify({"error": "Notification not found."}), 404
    return jsonify({"ok": True, "id": notif_id}), 200


@notifications_bp.route("/read-all", methods=["POST"])
@auth_required
def mark_all_read() -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
    return jsonify({"ok": True}), 200


@notifications_bp.route("/generate-course-alerts", methods=["POST"])
@auth_required
def generate_course_alerts() -> Any:
    user = g.current_user
    user_id = user["id"]
    now = utc_now_iso()

    with db_session() as conn:
        res_row = conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        if not res_row:
            return jsonify({"error": "Create or upload a resume first to personalize course notifications."}), 400

        resume = _serialize_resume(res_row)
        jobs = [dict(r) for r in conn.execute("SELECT * FROM jobs").fetchall()]
        for j in jobs:
            j["required_skills"] = parse_json_col(j["required_skills_json"], [])
            j["nice_to_have"] = parse_json_col(j["nice_to_have_json"], [])

        courses = [dict(r) for r in conn.execute("SELECT * FROM courses").fetchall()]
        for c in courses:
            c["skill_tags"] = parse_json_col(c["skill_tags_json"], [])

        gaps = compute_skill_gaps(resume, jobs, courses, target_role=user.get("target_role") or resume["target_role"])
        existing_course_ids = {
            r["course_id"]
            for r in conn.execute("SELECT course_id FROM notifications WHERE user_id = ? AND course_id IS NOT NULL", (user_id,)).fetchall()
        }

        added = 0
        for gap in gaps.get("missing_gaps", []):
            c = gap.get("recommended_course")
            if c and c["id"] not in existing_course_ids:
                conn.execute(
                    """
                    INSERT INTO notifications (user_id, category, title, message, skill_tag, course_id, cta_label, cta_url, is_read, created_at)
                    VALUES (?, 'course_promo', ?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        user_id,
                        f"Improve '{gap['skill']}' ({gap['market_demand_pct']}% role demand)",
                        f"NEXORA detected a skill gap in {gap['skill']}. Upgrade with '{c['title']}' ({c['provider']}) for ${c['sale_price_usd']:.0f} (regularly ${c['price_usd']:.0f}).",
                        gap["skill"],
                        c["id"],
                        f"Enroll · ${c['sale_price_usd']:.0f}",
                        c["url"],
                        now,
                    ),
                )
                existing_course_ids.add(c["id"])
                added += 1
                if added >= 2:
                    break

        if added == 0:
            # Find any unread/new top course not yet notified
            for c in courses:
                if c["id"] not in existing_course_ids:
                    tag = (c["skill_tags"] or ["Career Strategy"])[0]
                    conn.execute(
                        """
                        INSERT INTO notifications (user_id, category, title, message, skill_tag, course_id, cta_label, cta_url, is_read, created_at)
                        VALUES (?, 'course_promo', ?, ?, ?, ?, ?, ?, 0, ?)
                        """,
                        (
                            user_id,
                            f"Level up in {tag}: {c['title']}",
                            f"Recommended paid certification by {c['provider']} ({c['rating']}★) — member price ${c['sale_price_usd']:.0f}.",
                            tag,
                            c["id"],
                            f"Enroll · ${c['sale_price_usd']:.0f}",
                            c["url"],
                            now,
                        ),
                    )
                    added += 1
                    break

    return jsonify({"added": added}), 200
