from collections import Counter
from typing import Any

from flask import Blueprint, g, jsonify, request

from db import db_session, parse_json_col, utc_now_iso
from nlp.enhancer import (
    compute_skill_gaps,
    generate_career_chat_reply,
    generate_interview_questions,
    predict_career_path,
)
from nlp.taxonomy import infer_role_family
from routes.jobs import get_ranked_jobs_for_user
from routes.resumes import _serialize_resume
from utils.auth_utils import auth_required

career_bp = Blueprint("career", __name__, url_prefix="/api")


def _serialize_course(row: Any) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "slug": d["slug"],
        "title": d["title"],
        "provider": d["provider"],
        "instructor": d["instructor"],
        "category": d["category"],
        "skill_tags": parse_json_col(d["skill_tags_json"], []),
        "level": d["level"],
        "duration": d["duration"],
        "price_usd": d["price_usd"],
        "sale_price_usd": d["sale_price_usd"],
        "rating": d["rating"],
        "students_count": d["students_count"],
        "url": d["url"],
        "description": d["description"],
    }


def _serialize_action_item(row: Any) -> dict[str, Any]:
    d = dict(row)
    course = None
    if d.get("course_id") and d.get("c_title"):
        course = {
            "id": d["course_id"],
            "title": d["c_title"],
            "provider": d["c_provider"],
            "price_usd": d["c_price_usd"],
            "sale_price_usd": d["c_sale_price_usd"],
            "url": d["c_url"],
        }
    return {
        "id": d["id"],
        "title": d["title"],
        "description": d["description"],
        "skill_tag": d["skill_tag"],
        "priority": d["priority"],
        "source_section": d["source_section"],
        "estimated_time": d["estimated_time"],
        "status": d["status"],
        "course_id": d["course_id"],
        "course": course,
        "created_at": d["created_at"],
        "completed_at": d["completed_at"],
    }


@career_bp.route("/dashboard", methods=["GET"])
@auth_required
def dashboard() -> Any:
    user = g.current_user
    user_id = user["id"]

    with db_session() as conn:
        ranked_jobs, primary_resume = get_ranked_jobs_for_user(conn, user_id)
        apps = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM applications WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        ]
        courses = [_serialize_course(r) for r in conn.execute("SELECT * FROM courses").fetchall()]
        unread_notifs = conn.execute(
            "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND is_read = 0",
            (user_id,),
        ).fetchone()["c"]
        trends_rows = conn.execute("SELECT * FROM skill_trends ORDER BY demand_score DESC LIMIT 5").fetchall()

    target_role = user.get("target_role") or (primary_resume or {}).get("target_role") or "Senior Product Designer"
    ats_score = (primary_resume or {}).get("ats_score", 76)

    if primary_resume:
        gap_info = compute_skill_gaps(primary_resume, ranked_jobs, courses, target_role=target_role)
        career_path = predict_career_path(primary_resume, target_role=target_role)
        avg_skills_match = gap_info["readiness_pct"]
        skills_breakdown = [
            {"name": s["skill"], "value": s["proficiency"], "present": s["present"]}
            for s in gap_info["skill_breakdown"][:5]
        ]
    else:
        avg_skills_match = 70
        career_path = {
            "role_family": infer_role_family(target_role),
            "current_tier": user.get("current_role") or "Specialist",
            "next_tier": target_role,
            "ladder": ["Mid-Level", "Senior", "Staff", "Lead"],
            "readiness_pct": 70,
            "estimated_months": 8,
        }
        skills_breakdown = [
            {"name": r["skill_name"], "value": r["demand_score"], "present": True}
            for r in trends_rows
        ]

    career_ready = min(98, int(round(ats_score * 0.45 + avg_skills_match * 0.40 + min(100, 60 + len(apps) * 5) * 0.15)))

    status_counts = Counter(a["status"] for a in apps)
    pipeline = [
        {"name": "Applied", "count": status_counts.get("Applied", 0), "color": "#526D82"},
        {"name": "Screening", "count": status_counts.get("Screening", 0), "color": "#9DB2BF"},
        {"name": "Interview", "count": status_counts.get("Interview", 0), "color": "#27374D"},
        {"name": "Offer", "count": status_counts.get("Offer", 0), "color": "#6F8C80"},
    ]
    total_apps = len(apps)
    # Build smooth activity series grounded in user's application count
    base_6m = [2, 3, 4, max(2, total_apps // 3), max(3, total_apps // 2), max(1, total_apps)]
    base_year = [1, 2, 2, 3, 4, 3, 5, 4, 6, max(3, total_apps // 2), max(4, total_apps - 1), max(1, total_apps)]

    high_matches = [j for j in ranked_jobs if j["match"] >= 75]

    return jsonify({
        "user": user,
        "primary_resume_id": primary_resume["id"] if primary_resume else None,
        "primary_resume_title": primary_resume["title"] if primary_resume else None,
        "metrics": {
            "career_ready": career_ready,
            "ats_score": ats_score,
            "jobs_discovered": len(ranked_jobs),
            "recommended_jobs": len(high_matches),
            "avg_skills_match": avg_skills_match,
            "total_applications": total_apps,
            "unread_notifications": unread_notifs,
        },
        "pipeline": pipeline,
        "activity": {
            "6m": {
                "labels": ["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"],
                "values": base_6m,
                "total": sum(base_6m),
            },
            "year": {
                "labels": ["Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"],
                "values": base_year,
                "total": sum(base_year),
            },
        },
        "skills_in_demand": skills_breakdown,
        "top_matches": ranked_jobs[:3],
        "career_path": career_path,
    }), 200


@career_bp.route("/career/skill-gaps", methods=["GET"])
@auth_required
def skill_gaps_endpoint() -> Any:
    user = g.current_user
    user_id = user["id"]
    target_role = (request.args.get("target_role") or user.get("target_role") or "").strip()
    resume_id = request.args.get("resume_id")

    with db_session() as conn:
        if resume_id:
            res_row = conn.execute(
                "SELECT * FROM resumes WHERE id = ? AND (user_id = ? OR is_sample = 1)",
                (int(resume_id), user_id),
            ).fetchone()
        else:
            res_row = conn.execute(
                "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
                (user_id,),
            ).fetchone()
        if not res_row:
            return jsonify({"error": "No resume found. Create or upload a resume first."}), 404
        resume = _serialize_resume(res_row)
        jobs = [dict(r) for r in conn.execute("SELECT * FROM jobs").fetchall()]
        for j in jobs:
            j["required_skills"] = parse_json_col(j["required_skills_json"], [])
            j["nice_to_have"] = parse_json_col(j["nice_to_have_json"], [])
        courses = [_serialize_course(r) for r in conn.execute("SELECT * FROM courses").fetchall()]

    analysis = compute_skill_gaps(resume, jobs, courses, target_role=target_role or resume["target_role"])
    return jsonify({"skill_gaps": analysis, "resume_id": resume["id"], "resume_title": resume["title"]}), 200


@career_bp.route("/action-plan", methods=["GET", "POST"])
@auth_required
def action_plan_collection() -> Any:
    user_id = g.current_user["id"]
    if request.method == "GET":
        with db_session() as conn:
            rows = conn.execute(
                """
                SELECT a.*, c.title AS c_title, c.provider AS c_provider,
                       c.price_usd AS c_price_usd, c.sale_price_usd AS c_sale_price_usd,
                       c.url AS c_url
                FROM action_plan_items a
                LEFT JOIN courses c ON a.course_id = c.id
                WHERE a.user_id = ?
                ORDER BY
                    CASE a.status WHEN 'in_progress' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END,
                    a.created_at DESC
                """,
                (user_id,),
            ).fetchall()
        items = [_serialize_action_item(r) for r in rows]
        return jsonify({"items": items}), 200

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Action item title is required."}), 400
    now = utc_now_iso()

    with db_session() as conn:
        # Avoid exact duplicate active items
        existing = conn.execute(
            "SELECT id FROM action_plan_items WHERE user_id = ? AND LOWER(title) = LOWER(?) AND status != 'completed'",
            (user_id, title),
        ).fetchone()
        if existing:
            return jsonify({"error": "This goal is already in your active Action Plan."}), 409

        cur = conn.execute(
            """
            INSERT INTO action_plan_items (
                user_id, title, description, skill_tag, priority, source_section,
                estimated_time, status, course_id, created_at
            ) VALUES (?, ?, ?, ?, ?, 'Skill Gap Analysis', ?, ?, ?, ?)
            """,
            (
                user_id,
                title,
                (data.get("description") or "").strip(),
                (data.get("skill_tag") or "").strip(),
                data.get("priority") or "High",
                (data.get("estimated_time") or "2 weeks").strip(),
                data.get("status") or "pending",
                data.get("course_id"),
                now,
            ),
        )
        row = conn.execute(
            """
            SELECT a.*, c.title AS c_title, c.provider AS c_provider,
                   c.price_usd AS c_price_usd, c.sale_price_usd AS c_sale_price_usd,
                   c.url AS c_url
            FROM action_plan_items a
            LEFT JOIN courses c ON a.course_id = c.id
            WHERE a.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()

    return jsonify({"item": _serialize_action_item(row)}), 201


@career_bp.route("/action-plan/<int:item_id>", methods=["PATCH", "DELETE"])
@auth_required
def action_plan_item(item_id: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM action_plan_items WHERE id = ? AND user_id = ?",
            (item_id, user_id),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Action plan item not found."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM action_plan_items WHERE id = ?", (item_id,))
            return jsonify({"ok": True}), 200

        data = request.get_json(silent=True) or {}
        new_status = data.get("status") or existing["status"]
        if new_status not in {"pending", "in_progress", "completed"}:
            return jsonify({"error": "Invalid status."}), 400
        completed_at = utc_now_iso() if new_status == "completed" else None

        conn.execute(
            """
            UPDATE action_plan_items
            SET title = ?, description = ?, priority = ?, status = ?, completed_at = ?
            WHERE id = ?
            """,
            (
                (data.get("title") or existing["title"]).strip(),
                (data.get("description") if data.get("description") is not None else existing["description"]).strip(),
                data.get("priority") or existing["priority"],
                new_status,
                completed_at,
                item_id,
            ),
        )
        row = conn.execute(
            """
            SELECT a.*, c.title AS c_title, c.provider AS c_provider,
                   c.price_usd AS c_price_usd, c.sale_price_usd AS c_sale_price_usd,
                   c.url AS c_url
            FROM action_plan_items a
            LEFT JOIN courses c ON a.course_id = c.id
            WHERE a.id = ?
            """,
            (item_id,),
        ).fetchone()

    return jsonify({"item": _serialize_action_item(row)}), 200


@career_bp.route("/career/trends", methods=["GET"])
@auth_required
def trends_endpoint() -> Any:
    role_family = (request.args.get("role_family") or "").strip()
    with db_session() as conn:
        if role_family and role_family.lower() != "all":
            rows = conn.execute(
                "SELECT * FROM skill_trends WHERE role_family = ? ORDER BY growth_pct DESC",
                (role_family,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM skill_trends ORDER BY growth_pct DESC").fetchall()
        courses = [_serialize_course(r) for r in conn.execute("SELECT * FROM courses").fetchall()]

    return jsonify({"trends": [dict(r) for r in rows], "courses": courses}), 200


@career_bp.route("/career/path", methods=["GET"])
@auth_required
def career_path_endpoint() -> Any:
    user = g.current_user
    target_role = (request.args.get("target_role") or user.get("target_role") or "").strip()
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
            (user["id"],),
        ).fetchone()
    resume = _serialize_resume(row) if row else {
        "target_role": target_role,
        "skills": [],
        "experience_years": user.get("experience_years", 3),
        "raw_text": target_role,
    }
    return jsonify({"career_path": predict_career_path(resume, target_role=target_role)}), 200


@career_bp.route("/career/interview-questions", methods=["POST"])
@auth_required
def interview_questions_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    user = g.current_user
    target_role = (data.get("target_role") or user.get("target_role") or "").strip()
    company = (data.get("company") or "").strip()

    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
            (user["id"],),
        ).fetchone()
    resume = _serialize_resume(row) if row else {
        "target_role": target_role,
        "skills": [],
        "raw_text": target_role,
    }
    return jsonify({"interview_pack": generate_interview_questions(resume, target_role=target_role, company=company)}), 200


@career_bp.route("/chat/sessions", methods=["GET", "POST"])
@auth_required
def chat_sessions() -> Any:
    user = g.current_user
    user_id = user["id"]
    if request.method == "GET":
        with db_session() as conn:
            rows = conn.execute(
                "SELECT * FROM chat_sessions WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return jsonify({"sessions": [dict(r) for r in rows]}), 200

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "New career conversation").strip()
    now = utc_now_iso()
    first_name = user["full_name"].split()[0]
    with db_session() as conn:
        cur = conn.execute(
            "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (user_id, title, now, now),
        )
        sid = cur.lastrowid
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
            (sid, f"Hi {first_name}! I'm synced with your resume, jobs, and Skill Gap Action Plan. What would you like to explore?", now),
        )
        session_row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (sid,)).fetchone()
    return jsonify({"session": dict(session_row)}), 201


@career_bp.route("/chat/sessions/<int:session_id>/messages", methods=["GET", "POST"])
@auth_required
def chat_messages(session_id: int) -> Any:
    user = g.current_user
    user_id = user["id"]

    with db_session() as conn:
        sess = conn.execute(
            "SELECT * FROM chat_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
        if not sess:
            return jsonify({"error": "Chat session not found."}), 404

        if request.method == "GET":
            msgs = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
                    (session_id,),
                ).fetchall()
            ]
            return jsonify({"messages": msgs}), 200

        data = request.get_json(silent=True) or {}
        content = (data.get("message") or "").strip()
        if not content:
            return jsonify({"error": "Message cannot be empty."}), 400

        now = utc_now_iso()
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, 'user', ?, ?)",
            (session_id, content, now),
        )

        # Build live NLP context from DB
        ranked_jobs, primary_resume = get_ranked_jobs_for_user(conn, user_id)
        courses = [_serialize_course(r) for r in conn.execute("SELECT * FROM courses").fetchall()]
        action_rows = conn.execute(
            """
            SELECT a.*, c.title AS c_title, c.provider AS c_provider,
                   c.price_usd AS c_price_usd, c.sale_price_usd AS c_sale_price_usd, c.url AS c_url
            FROM action_plan_items a LEFT JOIN courses c ON a.course_id = c.id
            WHERE a.user_id = ?
            """,
            (user_id,),
        ).fetchall()
        action_plan = [_serialize_action_item(r) for r in action_rows]
        skill_gaps = (
            compute_skill_gaps(primary_resume, ranked_jobs, courses, target_role=user.get("target_role") or primary_resume["target_role"])
            if primary_resume
            else {"readiness_pct": 70, "missing_gaps": []}
        )

        reply_obj = generate_career_chat_reply(content, user, primary_resume, ranked_jobs, skill_gaps, action_plan, courses)
        reply_now = utc_now_iso()
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
            (session_id, reply_obj["reply"], reply_now),
        )
        # Update session title if still default
        if sess["title"].startswith("New career"):
            short_title = content[:42] + ("..." if len(content) > 42 else "")
            conn.execute("UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?", (short_title, reply_now, session_id))
        else:
            conn.execute("UPDATE chat_sessions SET updated_at = ? WHERE id = ?", (reply_now, session_id))

        msgs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
        ]
    return jsonify({"messages": msgs, "intent": reply_obj["intent"]}), 200


@career_bp.route("/applications", methods=["GET", "POST"])
@auth_required
def applications_collection() -> Any:
    user_id = g.current_user["id"]
    if request.method == "GET":
        with db_session() as conn:
            rows = conn.execute(
                "SELECT * FROM applications WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return jsonify({"applications": [dict(r) for r in rows]}), 200

    data = request.get_json(silent=True) or {}
    company = (data.get("company") or "").strip()
    role = (data.get("role") or "").strip()
    status = data.get("status") or "Wishlist"
    if not company or not role:
        return jsonify({"error": "Company and role are required."}), 400
    if status not in {"Wishlist", "Applied", "Screening", "Interview", "Offer", "Rejected"}:
        return jsonify({"error": "Invalid application status."}), 400

    now = utc_now_iso()
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO applications (user_id, job_id, company, role, status, match_score, notes, next_step, applied_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                data.get("job_id"),
                company,
                role,
                status,
                int(data.get("match_score") or 85),
                (data.get("notes") or "").strip(),
                (data.get("next_step") or "Follow up in 5 days").strip(),
                now,
                now,
            ),
        )
        created = conn.execute("SELECT * FROM applications WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify({"application": dict(created)}), 201


@career_bp.route("/applications/<int:app_id>", methods=["PATCH", "DELETE"])
@auth_required
def application_detail(app_id: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM applications WHERE id = ? AND user_id = ?",
            (app_id, user_id),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Application not found."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
            return jsonify({"ok": True}), 200

        data = request.get_json(silent=True) or {}
        status = data.get("status") or existing["status"]
        if status not in {"Wishlist", "Applied", "Screening", "Interview", "Offer", "Rejected"}:
            return jsonify({"error": "Invalid application status."}), 400

        conn.execute(
            """
            UPDATE applications
            SET company = ?, role = ?, status = ?, notes = ?, next_step = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                (data.get("company") or existing["company"]).strip(),
                (data.get("role") or existing["role"]).strip(),
                status,
                (data.get("notes") if data.get("notes") is not None else existing["notes"]).strip(),
                (data.get("next_step") if data.get("next_step") is not None else existing["next_step"]).strip(),
                utc_now_iso(),
                app_id,
            ),
        )
        updated = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
    return jsonify({"application": dict(updated)}), 200


@career_bp.route("/courses", methods=["GET"])
@auth_required
def list_courses() -> Any:
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM courses ORDER BY rating DESC, id ASC").fetchall()
    return jsonify({"courses": [_serialize_course(r) for r in rows]}), 200


@career_bp.route("/search", methods=["GET"])
@auth_required
def global_search() -> Any:
    q = (request.args.get("q") or "").strip().lower()
    user_id = g.current_user["id"]
    if not q:
        return jsonify({"results": []}), 200

    results: list[dict[str, Any]] = []
    with db_session() as conn:
        for j in conn.execute("SELECT id, company, role, location FROM jobs").fetchall():
            if q in f"{j['company']} {j['role']} {j['location']}".lower():
                results.append({"type": "Job", "title": f"{j['role']} — {j['company']}", "subtitle": j["location"], "page": "Discover Jobs"})
        for r in conn.execute("SELECT id, title, target_role, is_sample FROM resumes WHERE user_id = ? OR is_sample = 1", (user_id,)).fetchall():
            if q in f"{r['title']} {r['target_role']}".lower():
                results.append({"type": "Sample Resume" if r["is_sample"] else "Resume", "title": r["title"], "subtitle": r["target_role"], "page": "Resume Analyzer"})
        for c in conn.execute("SELECT id, title, provider, sale_price_usd FROM courses").fetchall():
            if q in f"{c['title']} {c['provider']}".lower():
                results.append({"type": "Course", "title": c["title"], "subtitle": f"{c['provider']} · ${c['sale_price_usd']:.0f}", "page": "Skill Gap Analysis"})

    return jsonify({"results": results[:12]}), 200
