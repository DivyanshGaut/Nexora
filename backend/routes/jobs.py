from typing import Any

from flask import Blueprint, g, jsonify, request

from db import db_session, parse_json_col, utc_now_iso
from nlp.matcher import (
    analyze_job_description,
    classify_job_description,
    score_resume_vs_job,
)
from nlp.parser import parse_resume_text, resume_to_plain_text
from nlp.taxonomy import extract_skills, tfidf_cosine_similarity
from routes.resumes import _serialize_resume
from utils.auth_utils import auth_required

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api/jobs")


def _hydrate_job(row: Any) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "company": d["company"],
        "logo": d["logo"],
        "role": d["role"],
        "role_family": d["role_family"],
        "seniority": d["seniority"],
        "work_mode": d["work_mode"],
        "location": d["location"],
        "salary_min": d["salary_min"],
        "salary_max": d["salary_max"],
        "salary": d["salary_display"],
        "source": d["source"],
        "source_url": d["source_url"],
        "posted_at": d["posted_at"],
        "description": d["description"],
        "required_skills": parse_json_col(d["required_skills_json"], []),
        "nice_to_have": parse_json_col(d["nice_to_have_json"], []),
        "outcomes": parse_json_col(d["outcomes_json"], []),
        "verified": bool(d["verified"]),
    }


def get_ranked_jobs_for_user(conn: Any, user_id: int) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    primary_row = conn.execute(
        "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    resume = _serialize_resume(primary_row) if primary_row else None

    job_rows = conn.execute("SELECT * FROM jobs ORDER BY id ASC").fetchall()
    saved_ids = {
        r["job_id"]
        for r in conn.execute("SELECT job_id FROM saved_jobs WHERE user_id = ?", (user_id,)).fetchall()
    }
    hydrated = [_hydrate_job(r) for r in job_rows]
    corpus = [f"{j['role']} {j['description']} {' '.join(j['required_skills'])}" for j in hydrated]

    ranked: list[dict[str, Any]] = []
    for j in hydrated:
        if resume:
            scored = score_resume_vs_job(resume, j, corpus=corpus)
        else:
            scored = {
                "match": 75,
                "matched_skills": j["required_skills"][:3],
                "missing_skills": j["required_skills"][3:],
                "tfidf_similarity_pct": 65,
                "skill_coverage_pct": 70,
                "reasons": [],
            }
        ranked.append({
            **j,
            "saved": j["id"] in saved_ids,
            "match": scored["match"],
            "skills": scored["matched_skills"] or j["required_skills"][:3],
            "matched_skills": scored["matched_skills"],
            "missing": scored["missing_skills"],
            "missing_skills": scored["missing_skills"],
            "reasons": scored["reasons"],
            "tfidf_similarity_pct": scored["tfidf_similarity_pct"],
        })

    ranked.sort(key=lambda item: item["match"], reverse=True)
    return ranked, resume


@jobs_bp.route("", methods=["GET"])
@auth_required
def list_jobs() -> Any:
    user_id = g.current_user["id"]
    query = (request.args.get("q") or "").strip().lower()
    location = (request.args.get("location") or "").strip().lower()
    work_mode = (request.args.get("work_mode") or "").strip().lower()
    seniority = (request.args.get("seniority") or "").strip().lower()
    min_salary = int(request.args.get("min_salary") or 0)
    saved_only = request.args.get("saved_only", "false").lower() == "true"

    with db_session() as conn:
        ranked, _ = get_ranked_jobs_for_user(conn, user_id)

    filtered = []
    for j in ranked:
        if saved_only and not j["saved"]:
            continue
        if query:
            haystack = f"{j['role']} {j['company']} {j['role_family']} {' '.join(j['required_skills'])} {j['description']}".lower()
            if query not in haystack:
                continue
        if location and location not in j["location"].lower() and location not in j["work_mode"].lower():
            continue
        if work_mode and work_mode != "all" and work_mode not in j["work_mode"].lower():
            continue
        if seniority and seniority != "all" and seniority not in j["seniority"].lower():
            continue
        if min_salary and j["salary_max"] < min_salary:
            continue
        filtered.append(j)

    return jsonify({"jobs": filtered, "total": len(filtered)}), 200


@jobs_bp.route("/<int:job_id>/save", methods=["POST"])
@auth_required
def toggle_save_job(job_id: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        job = conn.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            return jsonify({"error": "Job not found."}), 404
        existing = conn.execute(
            "SELECT id FROM saved_jobs WHERE user_id = ? AND job_id = ?",
            (user_id, job_id),
        ).fetchone()
        if existing:
            conn.execute("DELETE FROM saved_jobs WHERE id = ?", (existing["id"],))
            saved = False
        else:
            conn.execute(
                "INSERT INTO saved_jobs (user_id, job_id, created_at) VALUES (?, ?, ?)",
                (user_id, job_id, utc_now_iso()),
            )
            saved = True
    return jsonify({"job_id": job_id, "saved": saved}), 200


@jobs_bp.route("/analyze-jd", methods=["POST"])
@auth_required
def analyze_jd_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    jd_text = (data.get("job_description") or data.get("text") or "").strip()
    if len(jd_text) < 25:
        return jsonify({"error": "Please paste a job description (at least 25 characters)."}), 400

    user_id = g.current_user["id"]
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        resume = _serialize_resume(row) if row else None

    result = analyze_job_description(jd_text, resume=resume)
    return jsonify({"analysis": result}), 200


@jobs_bp.route("/classify-jd", methods=["POST"])
@auth_required
def classify_jd_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    jd_text = (data.get("job_description") or data.get("text") or "").strip()
    if len(jd_text) < 20:
        return jsonify({"error": "Please paste a job description to classify."}), 400
    result = classify_job_description(jd_text)
    return jsonify({"classification": result}), 200


@jobs_bp.route("/similarity", methods=["POST"])
@auth_required
def similarity_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    jd_text = (data.get("job_description") or "").strip()
    if len(jd_text) < 20:
        return jsonify({"error": "Please provide a job description to check similarity."}), 400

    user_id = g.current_user["id"]
    resume_id = data.get("resume_id")
    resume_text_raw = (data.get("resume_text") or "").strip()

    with db_session() as conn:
        if resume_id:
            row = conn.execute(
                "SELECT * FROM resumes WHERE id = ? AND (user_id = ? OR is_sample = 1)",
                (int(resume_id), user_id),
            ).fetchone()
            resume = _serialize_resume(row) if row else None
        elif resume_text_raw:
            resume = parse_resume_text(resume_text_raw)
        else:
            row = conn.execute(
                "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
                (user_id,),
            ).fetchone()
            resume = _serialize_resume(row) if row else None

    if not resume:
        return jsonify({"error": "No resume selected or provided."}), 400

    res_text = resume_to_plain_text(resume)
    jd_skills = extract_skills(jd_text)
    res_skills = list(dict.fromkeys(list(resume.get("skills") or []) + extract_skills(res_text)))
    res_lower = {s.lower() for s in res_skills}

    matched = [s for s in jd_skills if s.lower() in res_lower or s.lower() in res_text.lower()]
    missing = [s for s in jd_skills if s not in matched]

    cosine = tfidf_cosine_similarity(res_text, jd_text)
    skill_ratio = len(matched) / max(1, len(jd_skills))
    overall_sim = min(98, max(18, int(round((skill_ratio * 0.62 + min(1.0, cosine * 1.75) * 0.38) * 100))))

    quick_wins = [
        f"Add explicit experience bullets demonstrating {sk}" for sk in missing[:3]
    ] or ["Quantify outcomes using percentages or user-impact metrics aligned to the JD."]

    return jsonify({
        "similarity": {
            "overall_similarity_pct": overall_sim,
            "tfidf_cosine_pct": int(round(cosine * 100)),
            "skills_matched_count": len(matched),
            "skills_total_count": len(jd_skills),
            "matched_skills": matched,
            "missing_skills": missing,
            "quick_wins": quick_wins,
            "resume_title": resume.get("title") or resume.get("full_name") or "Resume",
        }
    }), 200
