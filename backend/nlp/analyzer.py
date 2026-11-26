import re
from typing import Any

from nlp.parser import estimate_experience_years, resume_to_plain_text
from nlp.taxonomy import (
    ROLE_BENCHMARKS,
    STRONG_ACTION_VERBS,
    WEAK_PHRASES,
    extract_skills,
    extract_skills_with_categories,
    infer_role_family,
    split_sentences,
    tfidf_cosine_similarity,
    tokenize,
)

METRIC_RE = re.compile(
    r"(\d+(?:\.\d+)?%|\$\s?\d+[\d,.]*\s*[kKmMbB]?|\d+(?:\.\d+)?x\b|\b\d{1,3}(?:,\d{3})+\+?|\b\d+\s*(?:users|customers|clients|engineers|teams|months|weeks|days|hours|ms|sec|rps|projects|features)\b)",
    re.IGNORECASE,
)


def _count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    vowels = re.findall(r"[aeiouy]{1,2}", w)
    return max(1, len(vowels))


def _readability_metrics(text: str) -> dict[str, Any]:
    words = re.findall(r"[A-Za-z]+", text or "")
    sentences = split_sentences(text) or [text]
    word_count = len(words)
    sent_count = max(1, len(sentences))
    syllables = sum(_count_syllables(w) for w in words)

    if word_count == 0:
        return {
            "word_count": 0,
            "sentence_count": 0,
            "flesch_reading_ease": 0.0,
            "flesch_kincaid_grade": 0.0,
            "readability_grade": "N/A",
            "lexical_diversity": 0.0,
        }

    asl = word_count / sent_count
    asw = syllables / word_count
    flesch_ease = max(0.0, min(100.0, 206.835 - 1.015 * asl - 84.6 * asw))
    fk_grade = max(1.0, min(18.0, 0.39 * asl + 11.8 * asw - 15.59))
    unique_tokens = len(set(w.lower() for w in words))
    ttr = round(unique_tokens / word_count, 2)

    if 42 <= flesch_ease <= 75 and 220 <= word_count <= 950:
        grade_letter = "A"
    elif 30 <= flesch_ease <= 82 and word_count >= 140:
        grade_letter = "B+"
    elif word_count >= 90:
        grade_letter = "B"
    else:
        grade_letter = "C"

    return {
        "word_count": word_count,
        "sentence_count": sent_count,
        "flesch_reading_ease": round(flesch_ease, 1),
        "flesch_kincaid_grade": round(fk_grade, 1),
        "readability_grade": grade_letter,
        "lexical_diversity": ttr,
    }


def _collect_bullets(resume: dict[str, Any], raw_text: str) -> list[str]:
    bullets: list[str] = []
    for exp in resume.get("experience") or []:
        highlights = exp.get("highlights") or []
        if isinstance(highlights, str):
            highlights = [h.strip() for h in highlights.split("\n") if h.strip()]
        for h in highlights:
            if h.strip():
                bullets.append(h.strip())
    if not bullets:
        for ln in (raw_text or "").splitlines():
            clean = ln.strip()
            if clean.startswith(("-", "*", "•", "▪")) or len(clean.split()) >= 7:
                candidate = clean.lstrip("-*•▪ ").strip()
                if "@" not in candidate and len(candidate.split()) >= 5:
                    bullets.append(candidate)
    return bullets[:20]


def analyze_resume(
    resume: dict[str, Any],
    target_role: str = "",
    job_description: str = "",
) -> dict[str, Any]:
    raw_text = resume_to_plain_text(resume)
    effective_role = target_role or str(resume.get("target_role") or "") or infer_role_family(raw_text)
    role_family = infer_role_family(effective_role + " " + raw_text)
    benchmark = ROLE_BENCHMARKS.get(role_family, ROLE_BENCHMARKS["Product Design"])

    found_skills_cat = extract_skills_with_categories(raw_text)
    explicit_skills = list(resume.get("skills") or [])
    found_skill_names = list(dict.fromkeys([s["name"] for s in found_skills_cat] + explicit_skills))

    # 1. Section & completeness checks
    has_email = bool(resume.get("email") or re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", raw_text))
    has_summary = len(str(resume.get("summary") or "")) > 35 or "summary" in raw_text.lower() or "profile" in raw_text.lower()
    has_experience = bool(resume.get("experience")) or "experience" in raw_text.lower()
    has_education = bool(resume.get("education")) or "education" in raw_text.lower() or bool(re.search(r"\b(b\.?s\.?|b\.?a\.?|m\.?s\.?|mba|bfa|b\.?tech|ph\.?d|university|institute)\b", raw_text, re.I))
    has_skills = len(found_skill_names) >= 4

    section_checks = [
        {"section": "Contact & Email", "passed": has_email, "detail": "Reachable email detected" if has_email else "Add a valid email address in header"},
        {"section": "Professional Summary", "passed": has_summary, "detail": "Clear executive narrative present" if has_summary else "Add a 2-3 sentence targeted summary"},
        {"section": "Work Experience", "passed": has_experience, "detail": "Experience entries & bullets parsed" if has_experience else "Include structured work history with dates"},
        {"section": "Education", "passed": has_education, "detail": "Education credentials recognized" if has_education else "Add degree and institution"},
        {"section": "Skills Taxonomy", "passed": has_skills, "detail": f"{len(found_skill_names)} skills indexed" if has_skills else "List at least 6 relevant core skills"},
    ]
    completeness_score = int(round((sum(1 for c in section_checks if c["passed"]) / len(section_checks)) * 100))

    # 2. Bullet diagnostics: quantification + action verb strength
    bullets = _collect_bullets(resume, raw_text)
    quantified_count = 0
    strong_verb_count = 0
    weak_bullets: list[dict[str, str]] = []

    for b in bullets:
        words = re.findall(r"[a-zA-Z]+", b.lower())
        first_word = words[0] if words else ""
        has_metric = bool(METRIC_RE.search(b))
        lower_b = b.lower()
        has_weak_phrase = any(lower_b.startswith(wp) or f" {wp}" in lower_b for wp in WEAK_PHRASES)
        has_strong_verb = first_word in STRONG_ACTION_VERBS and not has_weak_phrase

        if has_metric:
            quantified_count += 1
        if has_strong_verb:
            strong_verb_count += 1

        if not has_metric or has_weak_phrase or not has_strong_verb:
            reasons = []
            if has_weak_phrase or not has_strong_verb:
                reasons.append("Weak/passive opener")
            if not has_metric:
                reasons.append("Missing quantified impact")
            weak_bullets.append({
                "original": b,
                "issue": " & ".join(reasons),
                "suggestion": _suggest_bullet_improvement(b, effective_role),
            })

    total_bullets = max(1, len(bullets))
    impact_score = min(100, int(round((quantified_count / total_bullets) * 115))) if bullets else 35
    verb_score = min(100, int(round((strong_verb_count / total_bullets) * 110))) if bullets else 45

    # 3. Keyword & Role Relevance
    target_keywords = list(dict.fromkeys(benchmark["core_skills"] + benchmark["nice_to_have"]))
    if job_description.strip():
        jd_skills = extract_skills(job_description)
        if jd_skills:
            target_keywords = list(dict.fromkeys(jd_skills + benchmark["core_skills"][:4]))

    lower_skills = {s.lower() for s in found_skill_names}
    matched_keywords = [kw for kw in target_keywords if kw.lower() in lower_skills or kw.lower() in raw_text.lower()]
    missing_keywords = [kw for kw in target_keywords if kw not in matched_keywords]

    ontology_coverage = len(matched_keywords) / max(1, len(target_keywords))
    semantic_sim = (
        tfidf_cosine_similarity(raw_text, job_description)
        if job_description.strip()
        else tfidf_cosine_similarity(raw_text, f"{effective_role} {' '.join(benchmark['core_skills'])}")
    )
    keyword_score = min(100, int(round(ontology_coverage * 72 + semantic_sim * 42)))

    # 4. Readability
    readability = _readability_metrics(raw_text)
    wc = readability["word_count"]
    length_score = 95 if 220 <= wc <= 850 else (72 if 120 <= wc < 220 or 850 < wc <= 1200 else 48)
    readability_score = int(round(length_score * 0.65 + min(100, readability["flesch_reading_ease"] + 25) * 0.35))

    # 5. Composite ATS & Overall Score
    ats_score = int(
        round(
            completeness_score * 0.30
            + keyword_score * 0.32
            + impact_score * 0.20
            + verb_score * 0.10
            + readability_score * 0.08
        )
    )
    ats_score = max(25, min(99, ats_score))

    # 6. Actionable strengths & issues
    strengths: list[str] = []
    if completeness_score >= 80:
        strengths.append("All core ATS sections (Summary, Experience, Education, Skills) are clearly structured.")
    if quantified_count >= 2:
        strengths.append(f"{quantified_count} experience bullet(s) include measurable outcomes and KPIs.")
    if strong_verb_count >= max(2, len(bullets) // 2):
        strengths.append(f"Strong active voice: {strong_verb_count}/{len(bullets)} bullets open with high-impact verbs.")
    if len(matched_keywords) >= 5:
        strengths.append(f"Strong {role_family} keyword alignment ({len(matched_keywords)} target competencies verified).")
    if not strengths:
        strengths.append("Resume structure parsed cleanly into searchable tokens.")

    issues: list[dict[str, str]] = []
    if len(weak_bullets) > 0:
        issues.append({
            "severity": "high" if quantified_count < 2 else "medium",
            "title": f"{len(weak_bullets)} bullet(s) lack quantified impact or use passive phrasing",
            "detail": "Recruiters scan for numbers (%, $, time saved, scale). Reframe bullets using Action + Metric + Outcome.",
        })
    if missing_keywords:
        top_missing = ", ".join(missing_keywords[:4])
        issues.append({
            "severity": "high" if len(missing_keywords) >= 4 else "medium",
            "title": f"Missing high-demand keywords for {effective_role}",
            "detail": f"Consider weaving verified experience with: {top_missing}.",
        })
    if not has_summary:
        issues.append({
            "severity": "high",
            "title": "Missing or brief Professional Summary",
            "detail": "Add a 2-3 sentence pitch at the top highlighting years of experience and signature outcomes.",
        })
    if wc < 180:
        issues.append({
            "severity": "medium",
            "title": f"Resume text is brief ({wc} words)",
            "detail": "Aim for 320–750 words so ATS parsers capture full context and depth of impact.",
        })

    # Top domain skills breakdown
    domain_counts: dict[str, int] = {}
    for item in found_skills_cat:
        domain_counts[item["category"]] = domain_counts.get(item["category"], 0) + 1

    # Impact upside estimate
    impact_upside = min(28, max(3, (96 - ats_score)))

    return {
        "overall_score": ats_score,
        "ats_score": ats_score,
        "impact_score": impact_score,
        "verb_strength_score": verb_score,
        "keyword_score": keyword_score,
        "completeness_score": completeness_score,
        "readability_score": readability_score,
        "readability": readability,
        "role_family": role_family,
        "target_role": effective_role,
        "experience_years": resume.get("experience_years") or estimate_experience_years(raw_text),
        "extracted_skills": found_skill_names,
        "skills_by_category": found_skills_cat,
        "domain_distribution": domain_counts,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords[:8],
        "section_checks": section_checks,
        "strengths": strengths,
        "issues": issues,
        "weak_bullets": weak_bullets[:5],
        "quantified_bullets": quantified_count,
        "total_bullets": len(bullets),
        "improvements_count": len(issues) + len(weak_bullets),
        "impact_upside_pct": impact_upside,
        "top_tokens": _top_keywords_tfidf(raw_text),
    }


def _top_keywords_tfidf(text: str, limit: int = 10) -> list[str]:
    from collections import Counter

    tokens = tokenize(text, remove_stopwords=True, include_bigrams=False)
    counts = Counter(tokens)
    return [tok for tok, _ in counts.most_common(limit)]


def _suggest_bullet_improvement(bullet: str, target_role: str) -> str:
    clean = bullet.strip().rstrip(".")
    lower = clean.lower()
    for wp in WEAK_PHRASES:
        if lower.startswith(wp):
            clean = clean[len(wp):].strip(" :-")
            break
    if not clean:
        clean = "core product deliverables"
    first = clean[0].lower() + clean[1:] if len(clean) > 1 else clean.lower()
    if METRIC_RE.search(clean):
        return f"Spearheaded {first}, aligning cross-functional teams around {target_role} quality goals."
    return f"Engineered and delivered {first}, driving a measurable +20% improvement in key team efficiency and user outcomes."
