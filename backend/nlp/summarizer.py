import math
import re
from collections import Counter
from typing import Any

import numpy as np

from nlp.analyzer import METRIC_RE
from nlp.parser import estimate_experience_years, resume_to_plain_text
from nlp.taxonomy import (
    ROLE_BENCHMARKS,
    extract_skills_with_categories,
    infer_role_family,
    split_sentences,
    tokenize,
)


def _sentence_tfidf_matrix(sentences: list[str]) -> np.ndarray:
    tokenized = [tokenize(s, remove_stopwords=True, include_bigrams=False) for s in sentences]
    vocab: dict[str, int] = {}
    df: Counter[str] = Counter()
    for toks in tokenized:
        for t in set(toks):
            df[t] += 1
            if t not in vocab:
                vocab[t] = len(vocab)
    if not vocab:
        return np.zeros((len(sentences), 1), dtype=np.float64)

    n = len(sentences)
    mat = np.zeros((n, len(vocab)), dtype=np.float64)
    for i, toks in enumerate(tokenized):
        if not toks:
            continue
        counts = Counter(toks)
        total = len(toks)
        for t, c in counts.items():
            idx = vocab[t]
            idf = math.log((1 + n) / (1 + df[t])) + 1.0
            mat[i, idx] = (c / total) * idf
        norm = np.linalg.norm(mat[i])
        if norm > 0:
            mat[i] /= norm
    return mat


def _textrank_mmr_extract(sentences: list[str], top_k: int = 4) -> list[tuple[int, str, float]]:
    if not sentences:
        return []
    if len(sentences) <= top_k:
        return [(i, s, 1.0 / (i + 1)) for i, s in enumerate(sentences)]

    mat = _sentence_tfidf_matrix(sentences)
    sim_matrix = np.clip(mat @ mat.T, 0.0, 1.0)
    np.fill_diagonal(sim_matrix, 0.0)

    # Boost sentences containing quantified outcomes or role keywords slightly
    prior = np.ones(len(sentences), dtype=np.float64)
    for i, s in enumerate(sentences):
        if METRIC_RE.search(s):
            prior[i] *= 1.35
        if len(s.split()) >= 9:
            prior[i] *= 1.1
    prior /= prior.sum()

    # Row-normalize transition matrix
    row_sums = sim_matrix.sum(axis=1, keepdims=True)
    transition = np.divide(sim_matrix, row_sums, out=np.zeros_like(sim_matrix), where=row_sums > 0)

    # Power iteration (TextRank)
    damping = 0.85
    scores = prior.copy()
    for _ in range(30):
        scores = (1.0 - damping) * prior + damping * (transition.T @ scores)

    # MMR selection for non-redundant highlights
    selected_indices: list[int] = []
    lam = 0.72
    remaining = list(range(len(sentences)))
    while remaining and len(selected_indices) < top_k:
        best_idx = remaining[0]
        best_mmr = -1e9
        for idx in remaining:
            max_sim = max((float(sim_matrix[idx, s_idx]) for s_idx in selected_indices), default=0.0)
            mmr = lam * float(scores[idx]) - (1.0 - lam) * max_sim
            if mmr > best_mmr:
                best_mmr = mmr
                best_idx = idx
        selected_indices.append(best_idx)
        remaining.remove(best_idx)

    selected_indices.sort()
    return [(i, sentences[i], round(float(scores[i]), 4)) for i in selected_indices]


def _infer_seniority(years: float, text: str) -> str:
    lower = (text or "").lower()
    if any(k in lower for k in ["principal", "vp ", "director", "head of", "staff "]) or years >= 9:
        return "Staff / Lead"
    if "senior" in lower or "lead" in lower or years >= 5:
        return "Senior"
    if years >= 2.5:
        return "Mid-Level"
    return "Entry / Junior"


def _extract_career_themes(skills_cat: list[dict[str, str]], text: str) -> list[str]:
    cat_counts = Counter(item["category"] for item in skills_cat)
    themes: list[str] = []
    for cat, _ in cat_counts.most_common(3):
        themes.append(cat)
    lower = (text or "").lower()
    if any(w in lower for w in ["mentored", "led", "cross-functional", "stakeholder", "managed"]):
        if "Leadership & Mentoring" not in themes:
            themes.append("Leadership & Mentoring")
    if METRIC_RE.findall(text):
        themes.append("Outcome-Driven Execution")
    return themes[:4] or ["Technical & Product Execution"]


def summarize_resume(resume: dict[str, Any]) -> dict[str, Any]:
    raw_text = resume_to_plain_text(resume)
    skills_cat = extract_skills_with_categories(raw_text)
    explicit_skills = list(resume.get("skills") or [])
    all_skills = list(dict.fromkeys([s["name"] for s in skills_cat] + explicit_skills))

    role_hint = str(resume.get("target_role") or "")
    role_family = infer_role_family(role_hint + " " + raw_text)
    years = float(resume.get("experience_years") or estimate_experience_years(raw_text))
    seniority = _infer_seniority(years, raw_text)

    # Filter sentences suitable for TextRank summarization (skip short contact lines)
    raw_sentences = split_sentences(raw_text)
    content_sentences = [
        s for s in raw_sentences
        if "@" not in s and not re.match(r"^(summary|experience|education|skills|projects)$", s.strip(), re.I)
    ]

    extracted = _textrank_mmr_extract(content_sentences, top_k=4)
    key_highlights = [
        {"sentence": sent, "importance_score": score}
        for _idx, sent, score in extracted
    ]

    quantified_outcomes = [
        s for s in content_sentences if METRIC_RE.search(s)
    ][:5]

    themes = _extract_career_themes(skills_cat, raw_text)
    top_3_skills = ", ".join(all_skills[:4]) if all_skills else role_family
    exp_label = f"{int(years) if years.is_integer() else years}+ years"

    # Build polished executive narrative from extracted NLP facts + top TextRank sentence
    candidate_role = role_hint or ROLE_BENCHMARKS.get(role_family, {}).get("ladder", [role_family])[1]
    lead_highlight = extracted[0][1] if extracted else ""
    if lead_highlight and not lead_highlight.endswith("."):
        lead_highlight += "."

    executive_summary = (
        f"{seniority} {candidate_role} with {exp_label} of verified experience specializing in {top_3_skills}. "
        f"{lead_highlight + ' ' if lead_highlight else ''}"
        f"Demonstrates {', '.join(t.lower() for t in themes[:2])} with {len(quantified_outcomes)} quantified outcome(s) across {len(all_skills)} indexed skills."
    ).strip()

    # Categorized skills map
    grouped_skills: dict[str, list[str]] = {}
    for item in skills_cat:
        grouped_skills.setdefault(item["category"], []).append(item["name"])
    for sk in explicit_skills:
        if not any(sk in lst for lst in grouped_skills.values()):
            grouped_skills.setdefault("Additional Competencies", []).append(sk)

    return {
        "executive_summary": executive_summary,
        "candidate_name": resume.get("full_name") or "Candidate",
        "target_role": candidate_role,
        "role_family": role_family,
        "seniority": seniority,
        "experience_years": years,
        "skills_found_count": len(all_skills),
        "outcomes_count": len(quantified_outcomes),
        "top_skills": all_skills[:16],
        "grouped_skills": grouped_skills,
        "career_themes": themes,
        "key_highlights": key_highlights,
        "quantified_outcomes": quantified_outcomes,
        "algorithm": "TextRank (TF-IDF Cosine Graph + PageRank) & MMR Extractive Summarization",
    }
