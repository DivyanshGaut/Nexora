import json
import secrets
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, g, jsonify, request, send_file
from werkzeug.utils import secure_filename

from config import SAMPLE_DIR, UPLOAD_DIR
from db import db_session, parse_json_col, utc_now_iso
from nlp.analyzer import analyze_resume
from nlp.enhancer import enhance_bullets
from nlp.matcher import compare_resumes
from nlp.parser import extract_text_from_file, parse_resume_text, resume_to_plain_text
from nlp.summarizer import summarize_resume
from utils.auth_utils import auth_required
from utils.pdf_export import build_resume_pdf

resumes_bp = Blueprint("resumes", __name__, url_prefix="/api")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def _serialize_resume(row: Any) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "user_id": d["user_id"],
        "is_sample": bool(d["is_sample"]),
        "sample_slug": d.get("sample_slug"),
        "sample_category": d.get("sample_category"),
        "title": d["title"],
        "template_id": d["template_id"],
        "full_name": d["full_name"],
        "email": d["email"],
        "phone": d["phone"],
        "location": d["location"],
        "target_role": d["target_role"],
        "summary": d["summary"],
        "experience": parse_json_col(d["experience_json"], []),
        "education": parse_json_col(d["education_json"], []),
        "skills": parse_json_col(d["skills_json"], []),
        "projects": parse_json_col(d["projects_json"], []),
        "certifications": parse_json_col(d["certifications_json"], []),
        "raw_text": d["raw_text"],
        "source_type": d["source_type"],
        "file_name": d["file_name"],
        "ats_score": d["ats_score"],
        "analysis": parse_json_col(d["analysis_json"], {}),
        "nlp_summary": parse_json_col(d["summary_json"], {}),
        "is_primary": bool(d["is_primary"]),
        "version": d["version"],
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
    }


def _load_resume_for_nlp(conn: Any, user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    resume_id = data.get("resume_id")
    if resume_id:
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ? AND (user_id = ? OR is_sample = 1)",
            (int(resume_id), user_id),
        ).fetchone()
        if row:
            return _serialize_resume(row)

    text = (data.get("text") or data.get("raw_text") or "").strip()
    if text:
        parsed = parse_resume_text(text)
        if data.get("target_role"):
            parsed["target_role"] = data["target_role"].strip()
        return parsed

    if data.get("resume") and isinstance(data["resume"], dict):
        return data["resume"]

    primary = conn.execute(
        "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if primary:
        return _serialize_resume(primary)

    return {}


@resumes_bp.route("/templates", methods=["GET"])
@auth_required
def list_templates() -> Any:
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM resume_templates").fetchall()
    templates = []
    for r in rows:
        templates.append({
            "id": r["id"],
            "name": r["name"],
            "family": r["family"],
            "description": r["description"],
            "accent_color": r["accent_color"],
            "ats_compatibility": r["ats_compatibility"],
            "layout_config": parse_json_col(r["layout_config_json"], {}),
            "highlights": parse_json_col(r["highlights_json"], []),
        })
    return jsonify({"templates": templates}), 200


@resumes_bp.route("/templates/<template_id>/apply", methods=["POST"])
@auth_required
def apply_template(template_id: str) -> Any:
    data = request.get_json(silent=True) or {}
    resume_id = data.get("resume_id")
    user_id = g.current_user["id"]

    with db_session() as conn:
        tpl = conn.execute("SELECT * FROM resume_templates WHERE id = ?", (template_id,)).fetchone()
        if not tpl:
            return jsonify({"error": "Template not found."}), 404

        if resume_id:
            res = conn.execute("SELECT * FROM resumes WHERE id = ? AND user_id = ?", (int(resume_id), user_id)).fetchone()
        else:
            res = conn.execute(
                "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC LIMIT 1",
                (user_id,),
            ).fetchone()

        if not res:
            return jsonify({"error": "No resume found to apply template."}), 404

        conn.execute(
            "UPDATE resumes SET template_id = ?, updated_at = ? WHERE id = ?",
            (template_id, utc_now_iso(), res["id"]),
        )
        updated = conn.execute("SELECT * FROM resumes WHERE id = ?", (res["id"],)).fetchone()

    return jsonify({
        "message": f"Applied '{tpl['name']}' template.",
        "resume": _serialize_resume(updated),
    }), 200


@resumes_bp.route("/samples", methods=["GET"])
@auth_required
def list_samples() -> Any:
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM resumes WHERE is_sample = 1 ORDER BY id ASC").fetchall()
    return jsonify({"samples": [_serialize_resume(r) for r in rows]}), 200


@resumes_bp.route("/samples/<int:sample_id>/download", methods=["GET"])
@auth_required
def download_sample(sample_id: int) -> Any:
    fmt = (request.args.get("format") or "pdf").lower()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM resumes WHERE id = ? AND is_sample = 1", (sample_id,)).fetchone()
    if not row:
        return jsonify({"error": "Sample resume not found."}), 404

    sample = _serialize_resume(row)
    slug = sample.get("sample_slug") or f"sample-resume-{sample_id}"
    if fmt == "txt":
        txt_path = SAMPLE_DIR / f"{slug}.txt"
        content = txt_path.read_text(encoding="utf-8") if txt_path.exists() else resume_to_plain_text(sample)
        return Response(
            content,
            mimetype="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{slug}.txt"'},
        )

    pdf_path = SAMPLE_DIR / f"{slug}.pdf"
    pdf_bytes = pdf_path.read_bytes() if pdf_path.exists() else build_resume_pdf(sample)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'},
    )


@resumes_bp.route("/samples/<int:sample_id>/clone", methods=["POST"])
@auth_required
def clone_sample(sample_id: int) -> Any:
    data = request.get_json(silent=True) or {}
    use_my_profile = bool(data.get("use_my_profile", False))
    user = g.current_user
    now = utc_now_iso()

    with db_session() as conn:
        row = conn.execute("SELECT * FROM resumes WHERE id = ? AND is_sample = 1", (sample_id,)).fetchone()
        if not row:
            return jsonify({"error": "Sample resume not found."}), 404
        sample = _serialize_resume(row)

        full_name = user["full_name"] if use_my_profile else sample["full_name"]
        email = user["email"] if use_my_profile else sample["email"]
        title = f"{sample['target_role']} (From Sample)"
        payload = {
            **sample,
            "full_name": full_name,
            "email": email,
            "title": title,
        }
        raw = resume_to_plain_text(payload)
        payload["raw_text"] = raw
        analysis = analyze_resume(payload, target_role=payload["target_role"])
        summary_nlp = summarize_resume(payload)

        if data.get("make_primary", True):
            conn.execute("UPDATE resumes SET is_primary = 0 WHERE user_id = ?", (user["id"],))

        cur = conn.execute(
            """
            INSERT INTO resumes (
                user_id, is_sample, title, template_id, full_name, email, phone, location,
                target_role, summary, experience_json, education_json, skills_json,
                projects_json, certifications_json, raw_text, source_type, ats_score,
                analysis_json, summary_json, is_primary, version, created_at, updated_at
            ) VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'sample_clone', ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                user["id"], title, sample["template_id"], full_name, email, sample["phone"],
                sample["location"], sample["target_role"], sample["summary"],
                json.dumps(sample["experience"]), json.dumps(sample["education"]),
                json.dumps(sample["skills"]), json.dumps(sample["projects"]),
                json.dumps(sample["certifications"]), raw, analysis["ats_score"],
                json.dumps(analysis), json.dumps(summary_nlp),
                1 if data.get("make_primary", True) else 0, now, now,
            ),
        )
        new_id = cur.lastrowid
        conn.execute(
            "INSERT INTO resume_versions (resume_id, version_number, snapshot_json, ats_score, change_note, created_at) VALUES (?, 1, ?, ?, ?, ?)",
            (new_id, json.dumps(payload), analysis["ats_score"], f"Cloned from {sample['title']}", now),
        )
        created = conn.execute("SELECT * FROM resumes WHERE id = ?", (new_id,)).fetchone()

    return jsonify({"resume": _serialize_resume(created)}), 201


@resumes_bp.route("/resumes", methods=["GET"])
@auth_required
def list_resumes() -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY is_primary DESC, updated_at DESC",
            (user_id,),
        ).fetchall()
    return jsonify({"resumes": [_serialize_resume(r) for r in rows]}), 200


@resumes_bp.route("/resumes", methods=["POST"])
@auth_required
def create_resume() -> Any:
    data = request.get_json(silent=True) or {}
    user = g.current_user
    now = utc_now_iso()

    payload = {
        "title": (data.get("title") or f"{data.get('target_role') or 'Target'} Resume").strip(),
        "template_id": data.get("template_id") or "modern-slate",
        "full_name": (data.get("full_name") or user["full_name"]).strip(),
        "email": (data.get("email") or user["email"]).strip(),
        "phone": (data.get("phone") or "").strip(),
        "location": (data.get("location") or user.get("location") or "").strip(),
        "target_role": (data.get("target_role") or user.get("target_role") or "Product Designer").strip(),
        "summary": (data.get("summary") or "").strip(),
        "experience": data.get("experience") or [],
        "education": data.get("education") or [],
        "skills": data.get("skills") or [],
        "projects": data.get("projects") or [],
        "certifications": data.get("certifications") or [],
    }
    raw = (data.get("raw_text") or "").strip() or resume_to_plain_text(payload)
    payload["raw_text"] = raw
    analysis = analyze_resume(payload, target_role=payload["target_role"])
    summary_nlp = summarize_resume(payload)

    with db_session() as conn:
        make_primary = bool(data.get("is_primary", True))
        if make_primary:
            conn.execute("UPDATE resumes SET is_primary = 0 WHERE user_id = ?", (user["id"],))
        cur = conn.execute(
            """
            INSERT INTO resumes (
                user_id, is_sample, title, template_id, full_name, email, phone, location,
                target_role, summary, experience_json, education_json, skills_json,
                projects_json, certifications_json, raw_text, source_type, ats_score,
                analysis_json, summary_json, is_primary, version, created_at, updated_at
            ) VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'builder', ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                user["id"], payload["title"], payload["template_id"], payload["full_name"],
                payload["email"], payload["phone"], payload["location"], payload["target_role"],
                payload["summary"], json.dumps(payload["experience"]), json.dumps(payload["education"]),
                json.dumps(payload["skills"]), json.dumps(payload["projects"]),
                json.dumps(payload["certifications"]), raw, analysis["ats_score"],
                json.dumps(analysis), json.dumps(summary_nlp), 1 if make_primary else 0, now, now,
            ),
        )
        new_id = cur.lastrowid
        conn.execute(
            "INSERT INTO resume_versions (resume_id, version_number, snapshot_json, ats_score, change_note, created_at) VALUES (?, 1, ?, ?, ?, ?)",
            (new_id, json.dumps(payload), analysis["ats_score"], "Created resume", now),
        )
        created = conn.execute("SELECT * FROM resumes WHERE id = ?", (new_id,)).fetchone()

    return jsonify({"resume": _serialize_resume(created)}), 201


@resumes_bp.route("/resumes/<int:resume_id>", methods=["GET", "PUT", "DELETE"])
@auth_required
def resume_detail(resume_id: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ? AND user_id = ? AND is_sample = 0",
            (resume_id, user_id),
        ).fetchone()
        if not row:
            return jsonify({"error": "Resume not found."}), 404

        if request.method == "GET":
            return jsonify({"resume": _serialize_resume(row)}), 200

        if request.method == "DELETE":
            conn.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
            remaining = conn.execute(
                "SELECT id FROM resumes WHERE user_id = ? AND is_sample = 0 ORDER BY updated_at DESC LIMIT 1",
                (user_id,),
            ).fetchone()
            if remaining and row["is_primary"]:
                conn.execute("UPDATE resumes SET is_primary = 1 WHERE id = ?", (remaining["id"],))
            return jsonify({"ok": True}), 200

        data = request.get_json(silent=True) or {}
        cur_data = _serialize_resume(row)
        merged = {
            "title": (data.get("title") if data.get("title") is not None else cur_data["title"]).strip(),
            "template_id": data.get("template_id") or cur_data["template_id"],
            "full_name": (data.get("full_name") if data.get("full_name") is not None else cur_data["full_name"]).strip(),
            "email": (data.get("email") if data.get("email") is not None else cur_data["email"]).strip(),
            "phone": (data.get("phone") if data.get("phone") is not None else cur_data["phone"]).strip(),
            "location": (data.get("location") if data.get("location") is not None else cur_data["location"]).strip(),
            "target_role": (data.get("target_role") if data.get("target_role") is not None else cur_data["target_role"]).strip(),
            "summary": (data.get("summary") if data.get("summary") is not None else cur_data["summary"]).strip(),
            "experience": data.get("experience") if data.get("experience") is not None else cur_data["experience"],
            "education": data.get("education") if data.get("education") is not None else cur_data["education"],
            "skills": data.get("skills") if data.get("skills") is not None else cur_data["skills"],
            "projects": data.get("projects") if data.get("projects") is not None else cur_data["projects"],
            "certifications": data.get("certifications") if data.get("certifications") is not None else cur_data["certifications"],
        }
        raw = resume_to_plain_text(merged)
        merged["raw_text"] = raw
        analysis = analyze_resume(merged, target_role=merged["target_role"])
        summary_nlp = summarize_resume(merged)
        new_version = cur_data["version"] + 1
        now = utc_now_iso()

        if data.get("is_primary"):
            conn.execute("UPDATE resumes SET is_primary = 0 WHERE user_id = ?", (user_id,))
        is_primary = 1 if data.get("is_primary", cur_data["is_primary"]) else 0

        conn.execute(
            """
            UPDATE resumes SET
                title = ?, template_id = ?, full_name = ?, email = ?, phone = ?, location = ?,
                target_role = ?, summary = ?, experience_json = ?, education_json = ?,
                skills_json = ?, projects_json = ?, certifications_json = ?, raw_text = ?,
                ats_score = ?, analysis_json = ?, summary_json = ?, is_primary = ?,
                version = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                merged["title"], merged["template_id"], merged["full_name"], merged["email"],
                merged["phone"], merged["location"], merged["target_role"], merged["summary"],
                json.dumps(merged["experience"]), json.dumps(merged["education"]),
                json.dumps(merged["skills"]), json.dumps(merged["projects"]),
                json.dumps(merged["certifications"]), raw, analysis["ats_score"],
                json.dumps(analysis), json.dumps(summary_nlp), is_primary, new_version, now, resume_id,
            ),
        )
        conn.execute(
            "INSERT INTO resume_versions (resume_id, version_number, snapshot_json, ats_score, change_note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (resume_id, new_version, json.dumps(merged), analysis["ats_score"], data.get("change_note") or "Updated resume", now),
        )
        updated = conn.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,)).fetchone()

    return jsonify({"resume": _serialize_resume(updated)}), 200


@resumes_bp.route("/resumes/<int:resume_id>/versions", methods=["GET"])
@auth_required
def list_versions(resume_id: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        owner = conn.execute("SELECT id FROM resumes WHERE id = ? AND user_id = ?", (resume_id, user_id)).fetchone()
        if not owner:
            return jsonify({"error": "Resume not found."}), 404
        rows = conn.execute(
            "SELECT * FROM resume_versions WHERE resume_id = ? ORDER BY version_number DESC",
            (resume_id,),
        ).fetchall()
    versions = [
        {
            "id": r["id"],
            "version_number": r["version_number"],
            "ats_score": r["ats_score"],
            "change_note": r["change_note"],
            "created_at": r["created_at"],
            "snapshot": parse_json_col(r["snapshot_json"], {}),
        }
        for r in rows
    ]
    return jsonify({"versions": versions}), 200


@resumes_bp.route("/resumes/<int:resume_id>/restore/<int:version_number>", methods=["POST"])
@auth_required
def restore_version(resume_id: int, version_number: int) -> Any:
    user_id = g.current_user["id"]
    with db_session() as conn:
        owner = conn.execute("SELECT * FROM resumes WHERE id = ? AND user_id = ?", (resume_id, user_id)).fetchone()
        if not owner:
            return jsonify({"error": "Resume not found."}), 404
        ver = conn.execute(
            "SELECT * FROM resume_versions WHERE resume_id = ? AND version_number = ?",
            (resume_id, version_number),
        ).fetchone()
        if not ver:
            return jsonify({"error": "Version not found."}), 404

        snap = parse_json_col(ver["snapshot_json"], {})
        raw = resume_to_plain_text(snap)
        snap["raw_text"] = raw
        analysis = analyze_resume(snap, target_role=snap.get("target_role", ""))
        summary_nlp = summarize_resume(snap)
        new_ver = owner["version"] + 1
        now = utc_now_iso()

        conn.execute(
            """
            UPDATE resumes SET
                title = ?, template_id = ?, full_name = ?, email = ?, phone = ?, location = ?,
                target_role = ?, summary = ?, experience_json = ?, education_json = ?,
                skills_json = ?, projects_json = ?, certifications_json = ?, raw_text = ?,
                ats_score = ?, analysis_json = ?, summary_json = ?, version = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                snap.get("title", owner["title"]), snap.get("template_id", owner["template_id"]),
                snap.get("full_name", owner["full_name"]), snap.get("email", owner["email"]),
                snap.get("phone", ""), snap.get("location", ""), snap.get("target_role", ""),
                snap.get("summary", ""), json.dumps(snap.get("experience", [])),
                json.dumps(snap.get("education", [])), json.dumps(snap.get("skills", [])),
                json.dumps(snap.get("projects", [])), json.dumps(snap.get("certifications", [])),
                raw, analysis["ats_score"], json.dumps(analysis), json.dumps(summary_nlp),
                new_ver, now, resume_id,
            ),
        )
        conn.execute(
            "INSERT INTO resume_versions (resume_id, version_number, snapshot_json, ats_score, change_note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (resume_id, new_ver, json.dumps(snap), analysis["ats_score"], f"Restored v{version_number}", now),
        )
        updated = conn.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,)).fetchone()
    return jsonify({"resume": _serialize_resume(updated)}), 200


@resumes_bp.route("/resumes/<int:resume_id>/export", methods=["GET"])
@auth_required
def export_resume(resume_id: int) -> Any:
    user_id = g.current_user["id"]
    fmt = (request.args.get("format") or "pdf").lower()
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ? AND (user_id = ? OR is_sample = 1)",
            (resume_id, user_id),
        ).fetchone()
    if not row:
        return jsonify({"error": "Resume not found."}), 404
    res_data = _serialize_resume(row)
    safe_name = secure_filename(res_data["full_name"] or "resume") or "resume"
    if fmt == "txt":
        return Response(
            resume_to_plain_text(res_data),
            mimetype="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_Resume.txt"'},
        )
    pdf_bytes = build_resume_pdf(res_data)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_Resume.pdf"'},
    )


@resumes_bp.route("/resumes/upload", methods=["POST"])
@auth_required
def upload_resume() -> Any:
    if "file" not in request.files:
        return jsonify({"error": "Please select a resume file (.pdf, .docx, .txt, or .md)."}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "Empty filename."}), 400

    orig_name = secure_filename(f.filename)
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": f"Unsupported file format '{ext}'. Please upload PDF, DOCX, TXT, or MD."}), 400

    file_bytes = f.read()
    if not file_bytes:
        return jsonify({"error": "Uploaded file is empty."}), 400

    extracted_text = extract_text_from_file(orig_name, file_bytes)
    if len(extracted_text.strip()) < 25:
        return jsonify({
            "error": "Could not extract readable text from this file (it may be a scanned image PDF). Try a text-based PDF, DOCX, or TXT file.",
        }), 422

    user = g.current_user
    stored_name = f"u{user['id']}_{secrets.token_hex(6)}_{orig_name}"
    (UPLOAD_DIR / stored_name).write_bytes(file_bytes)

    target_role_override = (request.form.get("target_role") or "").strip()
    parsed = parse_resume_text(extracted_text, filename=orig_name)
    if target_role_override:
        parsed["target_role"] = target_role_override
    if not parsed.get("email"):
        parsed["email"] = user["email"]

    analysis = analyze_resume(parsed, target_role=parsed["target_role"])
    summary_nlp = summarize_resume(parsed)
    now = utc_now_iso()
    title = f"Uploaded — {orig_name}"
    make_primary = request.form.get("make_primary", "true").lower() != "false"

    with db_session() as conn:
        if make_primary:
            conn.execute("UPDATE resumes SET is_primary = 0 WHERE user_id = ?", (user["id"],))
        cur = conn.execute(
            """
            INSERT INTO resumes (
                user_id, is_sample, title, template_id, full_name, email, phone, location,
                target_role, summary, experience_json, education_json, skills_json,
                projects_json, certifications_json, raw_text, source_type, file_name,
                ats_score, analysis_json, summary_json, is_primary, version, created_at, updated_at
            ) VALUES (?, 0, ?, 'modern-slate', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'upload', ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                user["id"], title, parsed["full_name"], parsed["email"], parsed["phone"],
                parsed["location"], parsed["target_role"], parsed["summary"],
                json.dumps(parsed["experience"]), json.dumps(parsed["education"]),
                json.dumps(parsed["skills"]), json.dumps(parsed["projects"]),
                json.dumps(parsed["certifications"]), extracted_text, orig_name,
                analysis["ats_score"], json.dumps(analysis), json.dumps(summary_nlp),
                1 if make_primary else 0, now, now,
            ),
        )
        new_id = cur.lastrowid
        conn.execute(
            "INSERT INTO resume_versions (resume_id, version_number, snapshot_json, ats_score, change_note, created_at) VALUES (?, 1, ?, ?, ?, ?)",
            (new_id, json.dumps(parsed), analysis["ats_score"], f"Uploaded {orig_name}", now),
        )
        created = conn.execute("SELECT * FROM resumes WHERE id = ?", (new_id,)).fetchone()

    return jsonify({
        "resume": _serialize_resume(created),
        "analysis": analysis,
        "nlp_summary": summary_nlp,
        "extracted_text": extracted_text,
    }), 201


@resumes_bp.route("/resumes/analyze", methods=["POST"])
@auth_required
def analyze_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    user_id = g.current_user["id"]
    target_role = (data.get("target_role") or "").strip()
    job_description = (data.get("job_description") or "").strip()

    with db_session() as conn:
        resume_data = _load_resume_for_nlp(conn, user_id, data)
        if not resume_data:
            return jsonify({"error": "Provide resume text, select a resume, or upload a file to analyze."}), 400
        result = analyze_resume(resume_data, target_role=target_role, job_description=job_description)

        if data.get("resume_id") and not resume_data.get("is_sample"):
            conn.execute(
                "UPDATE resumes SET ats_score = ?, analysis_json = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (result["ats_score"], json.dumps(result), utc_now_iso(), int(data["resume_id"]), user_id),
            )
    return jsonify({"analysis": result, "resume_title": resume_data.get("title", "Custom Text")}), 200


@resumes_bp.route("/resumes/summarize", methods=["POST"])
@auth_required
def summarize_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    user_id = g.current_user["id"]

    with db_session() as conn:
        resume_data = _load_resume_for_nlp(conn, user_id, data)
        if not resume_data:
            return jsonify({"error": "Provide resume text or select a resume to summarize."}), 400
        result = summarize_resume(resume_data)
        if data.get("resume_id") and not resume_data.get("is_sample"):
            conn.execute(
                "UPDATE resumes SET summary_json = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (json.dumps(result), utc_now_iso(), int(data["resume_id"]), user_id),
            )
    return jsonify({"nlp_summary": result, "resume_title": resume_data.get("title", "Custom Text")}), 200


@resumes_bp.route("/resumes/compare", methods=["POST"])
@auth_required
def compare_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    user_id = g.current_user["id"]
    target_role = (data.get("target_role") or g.current_user.get("target_role") or "").strip()

    with db_session() as conn:
        res_a = _load_resume_for_nlp(conn, user_id, {"resume_id": data.get("resume_a_id"), "text": data.get("text_a")})
        res_b = _load_resume_for_nlp(conn, user_id, {"resume_id": data.get("resume_b_id"), "text": data.get("text_b")})
    if not res_a or not res_b:
        return jsonify({"error": "Select or paste two resumes to compare."}), 400
    comparison = compare_resumes(res_a, res_b, target_role=target_role)
    return jsonify({"comparison": comparison}), 200


@resumes_bp.route("/resumes/enhance", methods=["POST"])
@auth_required
def enhance_endpoint() -> Any:
    data = request.get_json(silent=True) or {}
    user_id = g.current_user["id"]
    target_role = (data.get("target_role") or g.current_user.get("target_role") or "").strip()

    bullets = data.get("bullets") or []
    if isinstance(bullets, str):
        bullets = [b.strip() for b in bullets.splitlines() if b.strip()]

    generated_summary = ""
    with db_session() as conn:
        resume_data = _load_resume_for_nlp(conn, user_id, data) if data.get("resume_id") or not bullets else None
        if resume_data:
            if not bullets:
                for exp in resume_data.get("experience") or []:
                    hl = exp.get("highlights") or []
                    if isinstance(hl, str):
                        hl = [h.strip() for h in hl.splitlines() if h.strip()]
                    bullets.extend(hl)
            summ = summarize_resume(resume_data)
            generated_summary = summ["executive_summary"]

    if not bullets and not generated_summary:
        return jsonify({"error": "Provide bullet points or select a resume to enhance."}), 400

    enhanced = enhance_bullets(bullets[:12], target_role=target_role)
    return jsonify({
        "enhanced_bullets": enhanced,
        "recommended_summary": generated_summary,
    }), 200
