import math
import re
from collections import Counter
from typing import Any

from nlp.analyzer import METRIC_RE, analyze_resume
from nlp.parser import estimate_experience_years, resume_to_plain_text
from nlp.taxonomy import (
    ROLE_BENCHMARKS,
    extract_skills,
    infer_role_family,
    split_sentences,
    tfidf_cosine_similarity,
    tokenize,
)


def score_resume_vs_job(resume: dict[str, Any], job: dict[str, Any], corpus: list[str] | None = None) -> dict[str, Any]:
    resume_text = resume_to_plain_text(resume)
    resume_skills = list(
        dict.fromkeys(list(resume.get("skills") or []) + extract_skills(resume_text))
    )
    resume_skills_lower = {s.lower() for s in resume_skills}

    req_skills = list(job.get("required_skills") or [])
    nice_skills = list(job.get("nice_to_have") or [])
    if not req_skills:
        req_skills = extract_skills(job.get("description") or "")

    matched_req = [s for s in req_skills if s.lower() in resume_skills_lower or s.lower() in resume_text.lower()]
    missing_req = [s for s in req_skills if s not in matched_req]
    matched_nice = [s for s in nice_skills if s.lower() in resume_skills_lower or s.lower() in resume_text.lower()]

    total_weight = len(req_skills) * 2.0 + len(nice_skills) * 1.0
    earned_weight = len(matched_req) * 2.0 + len(matched_nice) * 1.0
    skill_ratio = earned_weight / max(1.0, total_weight)

    job_text = f"{job.get('role', '')} {job.get('company', '')} {job.get('description', '')} {' '.join(req_skills)} {' '.join(nice_skills)}"
    tfidf_sim = tfidf_cosine_similarity(resume_text, job_text, corpus or [])

    # Seniority alignment bonus
    years = float(resume.get("experience_years") or estimate_experience_years(resume_text))
    seniority = (job.get("seniority") or "Senior").lower()
    if "staff" in seniority or "lead" in seniority or "principal" in seniority:
        seniority_score = 1.0 if years >= 6 else 0.72 if years >= 4 else 0.45
    elif "senior" in seniority:
        seniority_score = 1.0 if years >= 4.5 else 0.78 if years >= 3 else 0.52
    elif "mid" in seniority:
        seniority_score = 1.0 if years >= 2 else 0.75
    else:
        seniority_score = 0.95

    raw_match = (skill_ratio * 0.58 + min(1.0, tfidf_sim * 1.75) * 0.27 + seniority_score * 0.15) * 100
    match_pct = max(22, min(98, int(round(raw_match))))

    # Explainable AI reasons
    reasons: list[dict[str, str]] = []
    reasons.append({
        "title": "Core skills overlap",
        "detail": f"{len(matched_req)} of {max(1, len(req_skills))} priority skills verified ({', '.join(matched_req[:4]) or 'transferable foundations'}).",
    })
    reasons.append({
        "title": "Seniority alignment",
        "detail": f"{int(years) if years.is_integer() else years} years experience evaluated against {job.get('seniority', 'Senior')} role expectations.",
    })
    reasons.append({
        "title": "Semantic TF-IDF relevance",
        "detail": f"{int(round(tfidf_sim * 100))}% lexical/bigram context alignment with the role outcomes.",
    })

    return {
        "match": match_pct,
        "matched_skills": list(dict.fromkeys(matched_req + matched_nice)),
        "missing_skills": missing_req + [s for s in nice_skills if s not in matched_nice][:2],
        "tfidf_similarity_pct": int(round(tfidf_sim * 100)),
        "skill_coverage_pct": int(round(skill_ratio * 100)),
        "reasons": reasons,
    }


def analyze_job_description(jd_text: str, resume: dict[str, Any] | None = None) -> dict[str, Any]:
    text = (jd_text or "").strip()
    skills = extract_skills(text)
    sentences = split_sentences(text)

    # Split core vs nice-to-have heuristically by section cues
    lower = text.lower()
    nice_idx = min(
        [lower.find(cue) for cue in ["nice to have", "bonus", "preferred", "plus"] if cue in lower] or [len(text)]
    )
    core_text = text[:nice_idx]
    bonus_text = text[nice_idx:]

    core_skills = extract_skills(core_text) or skills[:8]
    nice_to_have = [s for s in extract_skills(bonus_text) if s not in core_skills]
    if not nice_to_have and len(skills) > len(core_skills):
        nice_to_have = [s for s in skills if s not in core_skills]

    outcomes = [s for s in sentences if METRIC_RE.search(s) or any(w in s.lower() for w in ["drive", "deliver", "scale", "own", "build", "improve", "lead"])][:6]
    salary_matches = re.findall(r"\$\s?\d{2,3}[kK]?(?:\s*[-–to]+\s*\$?\s?\d{2,3}[kK]?)?", text)

    classification = classify_job_description(text)

    match_result = None
    if resume:
        pseudo_job = {
            "role": classification["predicted_title"],
            "company": "Target Employer",
            "seniority": classification["seniority"]["label"],
            "description": text,
            "required_skills": core_skills,
            "nice_to_have": nice_to_have,
        }
        match_result = score_resume_vs_job(resume, pseudo_job)

    return {
        "classification": classification,
        "core_skills": core_skills,
        "nice_to_have": nice_to_have,
        "key_outcomes": outcomes,
        "salary_detected": salary_matches[0] if salary_matches else "Not specified",
        "word_count": len(tokenize(text, remove_stopwords=False)),
        "match_against_resume": match_result,
    }


def classify_job_description(jd_text: str) -> dict[str, Any]:
    text = (jd_text or "").strip()
    lower = text.lower()
    extracted = extract_skills(text)

    # Naive-Bayes-like log-likelihood / weighted ontology scoring across role families
    family_scores: dict[str, float] = {}
    for family, meta in ROLE_BENCHMARKS.items():
        score = 0.5
        for title in meta["titles"]:
            if title in lower:
                score += 4.5
        for sk in meta["core_skills"]:
            if sk in extracted:
                score += 2.2
        for sk in meta["nice_to_have"]:
            if sk in extracted:
                score += 1.0
        family_scores[family] = score

    # Softmax probabilities
    max_s = max(family_scores.values())
    exp_scores = {k: math.exp(v - max_s) for k, v in family_scores.items()}
    total_exp = sum(exp_scores.values())
    family_probs = sorted(
        [{"family": k, "confidence": round((v / total_exp) * 100, 1)} for k, v in exp_scores.items()],
        key=lambda x: x["confidence"],
        reverse=True,
    )
    top_family = family_probs[0]["family"]

    # Seniority classification
    seniority_cues = [
        ("Staff / Lead", ["staff", "principal", "lead", "director", "head of", "8+ years", "10+ years"]),
        ("Senior", ["senior", "sr.", "5+ years", "6+ years", "7+ years", "mentor"]),
        ("Mid-Level", ["mid-level", "intermediate", "2+ years", "3+ years", "4+ years"]),
        ("Junior / Entry", ["junior", "entry-level", "new grad", "associate", "0-2 years", "1+ year"]),
    ]
    sen_label = "Senior"
    sen_conf = 74
    for label, cues in seniority_cues:
        hits = sum(1 for c in cues if c in lower)
        if hits > 0:
            sen_label = label
            sen_conf = min(97, 72 + hits * 11)
            break

    # Work mode classification
    if any(w in lower for w in ["fully remote", "100% remote", "remote-first", "work from anywhere", "remote"]):
        work_mode = "Remote"
    elif "hybrid" in lower:
        work_mode = "Hybrid"
    elif any(w in lower for w in ["on-site", "onsite", "in-office"]):
        work_mode = "Onsite"
    else:
        work_mode = "Hybrid / Flexible"

    # Domain detection
    domain_cues = {
        "AI & Developer Tools": ["ai", "llm", "ml", "developer", "api", "sdk", "copilot", "automation"],
        "B2B SaaS & Productivity": ["saas", "b2b", "enterprise", "workflow", "workspace", "collaboration"],
        "FinTech & Payments": ["fintech", "payments", "banking", "billing", "ledger", "checkout"],
        "Data & Cloud Infrastructure": ["cloud", "warehouse", "pipeline", "analytics", "kubernetes", "observability"],
    }
    best_domain = "B2B SaaS & Tech"
    best_dom_hits = 0
    for dom, cues in domain_cues.items():
        hits = sum(1 for c in cues if re.search(rf"\b{re.escape(c)}\b", lower))
        if hits > best_dom_hits:
            best_dom_hits = hits
            best_domain = dom

    # Growth potential heuristic
    growth = "High" if len(extracted) >= 5 or "ai" in lower or "scale" in lower else "Moderate"

    ladder = ROLE_BENCHMARKS.get(top_family, ROLE_BENCHMARKS["Product Design"])["ladder"]
    predicted_title = ladder[2] if "Staff" in sen_label else (ladder[1] if sen_label == "Senior" else ladder[0])

    return {
        "role_family": {"label": top_family, "confidence": family_probs[0]["confidence"]},
        "family_distribution": family_probs,
        "seniority": {"label": sen_label, "confidence": sen_conf},
        "work_mode": work_mode,
        "domain": best_domain,
        "growth_potential": growth,
        "predicted_title": predicted_title,
        "detected_skills_count": len(extracted),
    }


def compare_resumes(resume_a: dict[str, Any], resume_b: dict[str, Any], target_role: str = "") -> dict[str, Any]:
    text_a = resume_to_plain_text(resume_a)
    text_b = resume_to_plain_text(resume_b)

    audit_a = analyze_resume(resume_a, target_role=target_role)
    audit_b = analyze_resume(resume_b, target_role=target_role)

    skills_a = set(audit_a["extracted_skills"])
    skills_b = set(audit_b["extracted_skills"])
    shared = sorted(skills_a & skills_b)
    only_a = sorted(skills_a - skills_b)
    only_b = sorted(skills_b - skills_a)

    cosine_sim = round(tfidf_cosine_similarity(text_a, text_b) * 100, 1)

    return {
        "resume_a": {
            "title": resume_a.get("title") or resume_a.get("full_name") or "Resume A",
            "ats_score": audit_a["ats_score"],
            "impact_score": audit_a["impact_score"],
            "keyword_score": audit_a["keyword_score"],
            "readability_grade": audit_a["readability"]["readability_grade"],
            "word_count": audit_a["readability"]["word_count"],
            "quantified_bullets": audit_a["quantified_bullets"],
            "skills_count": len(skills_a),
        },
        "resume_b": {
            "title": resume_b.get("title") or resume_b.get("full_name") or "Resume B",
            "ats_score": audit_b["ats_score"],
            "impact_score": audit_b["impact_score"],
            "keyword_score": audit_b["keyword_score"],
            "readability_grade": audit_b["readability"]["readability_grade"],
            "word_count": audit_b["readability"]["word_count"],
            "quantified_bullets": audit_b["quantified_bullets"],
            "skills_count": len(skills_b),
        },
        "deltas": {
            "ats_delta": audit_b["ats_score"] - audit_a["ats_score"],
            "impact_delta": audit_b["impact_score"] - audit_a["impact_score"],
            "skills_delta": len(skills_b) - len(skills_a),
            "cosine_similarity_pct": cosine_sim,
        },
        "shared_skills": shared,
        "unique_to_a": only_a,
        "unique_to_b": only_b,
        "winner": "B" if audit_b["ats_score"] > audit_a["ats_score"] else ("A" if audit_a["ats_score"] > audit_b["ats_score"] else "Tie"),
    }
