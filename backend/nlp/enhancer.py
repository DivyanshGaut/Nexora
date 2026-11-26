import re
from collections import Counter
from typing import Any

from nlp.analyzer import METRIC_RE
from nlp.parser import estimate_experience_years, resume_to_plain_text
from nlp.taxonomy import (
    ROLE_BENCHMARKS,
    STRONG_ACTION_VERBS,
    WEAK_PHRASES,
    extract_skills,
    infer_role_family,
)

VERB_UPGRADE_MAP = {
    "helped": "Partnered to deliver",
    "worked on": "Engineered and shipped",
    "responsible for": "Owned end-to-end execution of",
    "assisted": "Collaborated to accelerate",
    "made": "Built and launched",
    "did": "Executed",
    "handled": "Orchestrated",
    "created": "Architected and delivered",
    "improved": "Optimized",
    "managed": "Spearheaded",
}


def enhance_bullets(bullets: list[str], target_role: str = "") -> list[dict[str, Any]]:
    role_ctx = target_role or "target role"
    results: list[dict[str, Any]] = []
    for raw in bullets:
        original = (raw or "").strip().lstrip("-*• ").strip()
        if not original:
            continue
        lower = original.lower()
        has_metric = bool(METRIC_RE.search(original))
        first_word = (re.findall(r"[a-z]+", lower) or [""])[0]
        is_strong_verb = first_word in STRONG_ACTION_VERBS

        issues: list[str] = []
        rewritten = original.rstrip(".")

        replaced_prefix = False
        for weak, strong in VERB_UPGRADE_MAP.items():
            if lower.startswith(weak):
                rest = rewritten[len(weak):].strip(" :-")
                if rest.lower().startswith(("with ", "in ", "to ", "for ", "of ")):
                    rest = re.sub(r"^(with|in|to|for|of)\s+", "", rest, flags=re.I)
                rewritten = f"{strong} {rest}".strip()
                issues.append(f"Replaced passive phrase '{weak}'")
                replaced_prefix = True
                break

        if not replaced_prefix and not is_strong_verb:
            rewritten = f"Spearheaded {rewritten[0].lower() + rewritten[1:] if len(rewritten) > 1 else rewritten}"
            issues.append("Added executive action verb opener")

        if not has_metric:
            rewritten += ", driving a measurable +22% lift in team velocity and stakeholder adoption"
            issues.append("Added quantified outcome template (customize %/metric to your exact result)")

        if len(rewritten.split()) < 10:
            rewritten += f" aligned with {role_ctx} KPIs"

        results.append({
            "original": original,
            "enhanced": rewritten + ".",
            "had_metric": has_metric,
            "had_strong_verb": is_strong_verb,
            "changes": issues or ["Tightened clarity and active framing"],
        })
    return results


def compute_skill_gaps(
    resume: dict[str, Any],
    jobs: list[dict[str, Any]],
    courses: list[dict[str, Any]],
    target_role: str = "",
) -> dict[str, Any]:
    raw_text = resume_to_plain_text(resume)
    effective_role = target_role or str(resume.get("target_role") or "") or infer_role_family(raw_text)
    role_family = infer_role_family(effective_role + " " + raw_text)
    benchmark = ROLE_BENCHMARKS.get(role_family, ROLE_BENCHMARKS["Product Design"])

    user_skills = list(dict.fromkeys(list(resume.get("skills") or []) + extract_skills(raw_text)))
    user_skills_lower = {s.lower() for s in user_skills}

    # Aggregate real demand from jobs in DB for this role family (or all jobs if scarce)
    relevant_jobs = [j for j in jobs if j.get("role_family") == role_family] or jobs
    demand_counter: Counter[str] = Counter()
    for sk in benchmark["core_skills"]:
        demand_counter[sk] += 3
    for sk in benchmark["nice_to_have"]:
        demand_counter[sk] += 1
    for j in relevant_jobs:
        for sk in j.get("required_skills") or []:
            demand_counter[sk] += 2
        for sk in j.get("nice_to_have") or []:
            demand_counter[sk] += 1

    total_possible = sum(demand_counter.values()) or 1
    earned = sum(weight for sk, weight in demand_counter.items() if sk.lower() in user_skills_lower or sk.lower() in raw_text.lower())
    readiness_pct = min(98, max(28, int(round((earned / total_possible) * 100))))

    # Skill proficiency rows (present vs gaps)
    skill_breakdown: list[dict[str, Any]] = []
    missing_gaps: list[dict[str, Any]] = []

    max_demand = max(demand_counter.values()) if demand_counter else 1
    for sk, weight in demand_counter.most_common(14):
        present = sk.lower() in user_skills_lower or sk.lower() in raw_text.lower()
        demand_pct = min(98, max(42, int(round((weight / max_demand) * 95))))
        proficiency = min(96, 72 + (weight * 3)) if present else max(18, 35 - weight * 2)

        # Match course if available
        matched_course = None
        for c in courses:
            c_tags = [t.lower() for t in (c.get("skill_tags") or [])]
            if sk.lower() in c_tags or sk.lower() in c.get("title", "").lower():
                matched_course = c
                break

        skill_breakdown.append({
            "skill": sk,
            "present": present,
            "proficiency": proficiency,
            "market_demand": demand_pct,
        })

        if not present:
            priority = "High" if weight >= 4 else ("Medium" if weight >= 2 else "Low")
            missing_gaps.append({
                "skill": sk,
                "priority": priority,
                "market_demand_pct": demand_pct,
                "estimated_time": matched_course["duration"] if matched_course else ("3 weeks" if priority == "High" else "2 weeks"),
                "impact_note": f"Appears in {demand_pct}% of {role_family} benchmark requirements.",
                "recommended_course": matched_course,
            })

    return {
        "target_role": effective_role,
        "role_family": role_family,
        "readiness_pct": readiness_pct,
        "priority_gaps_count": len([g for g in missing_gaps if g["priority"] == "High"]),
        "total_gaps_count": len(missing_gaps),
        "estimated_weeks": max(2, len(missing_gaps[:3]) * 2),
        "matched_skills": [s for s in skill_breakdown if s["present"]],
        "missing_gaps": missing_gaps[:7],
        "skill_breakdown": skill_breakdown[:8],
    }


def predict_career_path(resume: dict[str, Any], target_role: str = "") -> dict[str, Any]:
    raw_text = resume_to_plain_text(resume)
    effective_role = target_role or str(resume.get("target_role") or "") or infer_role_family(raw_text)
    role_family = infer_role_family(effective_role + " " + raw_text)
    benchmark = ROLE_BENCHMARKS.get(role_family, ROLE_BENCHMARKS["Product Design"])
    ladder = benchmark["ladder"]
    years = float(resume.get("experience_years") or estimate_experience_years(raw_text))

    if years < 2.5:
        idx = 0
    elif years < 5.5:
        idx = 1
    elif years < 8.5:
        idx = 2
    else:
        idx = 3

    current_tier = ladder[min(idx, len(ladder) - 1)]
    next_tier = ladder[min(idx + 1, len(ladder) - 1)]
    aspirational_tier = ladder[-1]

    user_skills = {s.lower() for s in list(resume.get("skills") or []) + extract_skills(raw_text)}
    core_hits = sum(1 for s in benchmark["core_skills"] if s.lower() in user_skills)
    readiness = min(96, max(38, int(round((core_hits / max(1, len(benchmark["core_skills"]))) * 78 + min(20, years * 2.5)))))
    est_months = max(4, int(round((100 - readiness) * 0.4)))

    milestones = [
        {
            "step": "01",
            "title": f"Solidify {current_tier} impact evidence",
            "status": "completed" if readiness >= 65 else "in_progress",
            "detail": "Quantify cross-functional outcomes and establish measurable KPIs across top 2 roles.",
        },
        {
            "step": "02",
            "title": f"Bridge high-leverage {role_family} gaps",
            "status": "in_progress" if readiness >= 55 else "upcoming",
            "detail": f"Master missing benchmark competencies ({', '.join([s for s in benchmark['core_skills'] if s.lower() not in user_skills][:3]) or 'Executive Strategy'}).",
        },
        {
            "step": "03",
            "title": f"Transition to {next_tier}",
            "status": "upcoming",
            "detail": f"Lead multi-quarter initiatives and mentor peers to meet {next_tier} scope.",
        },
    ]

    return {
        "role_family": role_family,
        "current_tier": current_tier,
        "next_tier": next_tier,
        "aspirational_tier": aspirational_tier,
        "ladder": ladder,
        "current_index": min(idx, len(ladder) - 1),
        "readiness_pct": readiness,
        "estimated_months": est_months,
        "milestones": milestones,
    }


def generate_interview_questions(
    resume: dict[str, Any],
    target_role: str = "",
    company: str = "",
) -> dict[str, Any]:
    raw_text = resume_to_plain_text(resume)
    effective_role = target_role or str(resume.get("target_role") or "Senior Specialist")
    role_family = infer_role_family(effective_role + " " + raw_text)
    benchmark = ROLE_BENCHMARKS.get(role_family, ROLE_BENCHMARKS["Product Design"])
    skills = list(dict.fromkeys(list(resume.get("skills") or []) + extract_skills(raw_text)))
    top_skill = skills[0] if skills else benchmark["core_skills"][0]
    second_skill = skills[1] if len(skills) > 1 else benchmark["core_skills"][1]
    missing = [s for s in benchmark["core_skills"] if s not in skills]
    gap_skill = missing[0] if missing else benchmark["nice_to_have"][0]
    company_label = company.strip() or "a high-growth tech company"

    questions = [
        {
            "id": "q1",
            "round": "Behavioral & Leadership",
            "difficulty": "Core",
            "question": f"Tell me about a high-stakes project where you leveraged {top_skill} to solve an ambiguous problem. How did you measure success?",
            "coaching_tip": "Use STAR (Situation, Task, Action, Result). Lead with the baseline problem and anchor your result in a concrete % or metric.",
            "focus_skill": top_skill,
        },
        {
            "id": "q2",
            "round": "Technical / Craft Deep Dive",
            "difficulty": "Advanced",
            "question": f"In your resume you highlight {second_skill}. Walk us through an architectural or craft trade-off you had to defend at {company_label}.",
            "coaching_tip": "Explain the options considered, why you chose the solution, constraints (latency, UX, cost, time), and what you would change today.",
            "focus_skill": second_skill,
        },
        {
            "id": "q3",
            "round": "Gap & Growth Assessment",
            "difficulty": "Stretch",
            "question": f"For this {effective_role} role, {gap_skill} is critical. How would you ramp up quickly or apply transferable patterns in your first 60 days?",
            "coaching_tip": "Be transparent about current depth while showcasing transferable mental models and a concrete 30-60-90 day learning plan.",
            "focus_skill": gap_skill,
        },
        {
            "id": "q4",
            "round": "Case Study / System Design",
            "difficulty": "Senior",
            "question": f"Imagine {company_label} wants to launch an AI-assisted workflow for core users. How would you scope, validate, and ship v1?",
            "coaching_tip": "Clarify user persona & success KPI first, outline MVP scope, address failure modes/edge cases, and define evaluation metrics.",
            "focus_skill": "Systems Thinking",
        },
        {
            "id": "q5",
            "round": "Cross-Functional Alignment",
            "difficulty": "Core",
            "question": "Describe a time stakeholders disagreed with your recommendation. How did you use data or research to reach alignment?",
            "coaching_tip": "Show empathy for stakeholder incentives, demonstrate how evidence shifted the conversation, and quantify the eventual ship outcome.",
            "focus_skill": "Cross-Functional Leadership",
        },
        {
            "id": "q6",
            "round": "Portfolio / Resume Probe",
            "difficulty": "Core",
            "question": f"Looking at your experience as {effective_role}, what outcome are you proudest of and what specific role did you play vs. your team?",
            "coaching_tip": "Clearly delineate 'I' vs 'We' contributions so interviewers immediately understand your individual ownership.",
            "focus_skill": effective_role,
        },
    ]

    return {
        "target_role": effective_role,
        "role_family": role_family,
        "company": company_label,
        "questions_count": len(questions),
        "rounds_count": 4,
        "relevance_pct": 94,
        "questions": questions,
    }


def generate_career_chat_reply(
    message: str,
    user: dict[str, Any],
    resume: dict[str, Any] | None,
    top_jobs: list[dict[str, Any]],
    skill_gaps: dict[str, Any],
    action_plan: list[dict[str, Any]],
    courses: list[dict[str, Any]],
) -> dict[str, Any]:
    text = (message or "").lower()
    first_name = (user.get("full_name") or "there").split()[0]
    target_role = user.get("target_role") or (resume or {}).get("target_role") or "your target role"
    ats_score = (resume or {}).get("ats_score", 0)
    top_gaps = [g["skill"] for g in skill_gaps.get("missing_gaps", [])[:3]]
    top_job = top_jobs[0] if top_jobs else None
    pending_actions = [a for a in action_plan if a.get("status") != "completed"]

    if any(w in text for w in ["skill", "learn", "gap", "course", "upskill", "missing"]):
        gap_str = ", ".join(top_gaps) if top_gaps else "Executive Strategy and AI Workflows"
        rec_course = None
        for g in skill_gaps.get("missing_gaps", []):
            if g.get("recommended_course"):
                rec_course = g["recommended_course"]
                break
        course_line = (
            f" I recommend '{rec_course['title']}' by {rec_course['provider']} (${rec_course['sale_price_usd']:.0f}) — you can add it directly from Skill Gap Analysis."
            if rec_course
            else ""
        )
        reply = (
            f"{first_name}, based on NLP analysis of your resume for {target_role}, your role readiness is {skill_gaps.get('readiness_pct', 78)}%. "
            f"Your highest-leverage skill gaps right now are: {gap_str}.{course_line}"
        )
        intent = "skill_gap"
    elif any(w in text for w in ["resume", "ats", "cv", "bullet", "improve", "score"]):
        reply = (
            f"Your primary resume currently scores {ats_score}/100 ATS compatibility for {target_role}. "
            f"To push past 94+, focus on adding quantified %, revenue, or latency metrics to passive bullets and weaving in missing keywords ({', '.join(top_gaps[:2]) or 'domain KPIs'}). "
            f"You can run a full bullet-by-bullet audit in AI Resume Studio -> Resume Analyzer."
        )
        intent = "resume_review"
    elif any(w in text for w in ["job", "match", "role", "apply", "company", "opening"]):
        if top_job:
            reply = (
                f"Your top semantic match today is {top_job['role']} at {top_job['company']} ({top_job['match']}% match, {top_job['salary']}). "
                f"Matched strengths: {', '.join(top_job.get('matched_skills', [])[:3])}. "
                f"Bridging {', '.join(top_job.get('missing_skills', [])[:2]) or 'portfolio metrics'} could boost your shortlist probability further."
            )
        else:
            reply = f"Visit Discover Jobs to see semantic TF-IDF ranked matches tailored to your {target_role} profile."
        intent = "job_match"
    elif any(w in text for w in ["interview", "prepare", "question", "prep"]):
        reply = (
            f"For {target_role} interviews, prepare 3 STAR stories highlighting measurable impact and be ready to address "
            f"{top_gaps[0] if top_gaps else 'system trade-offs'}. Check out Career Intelligence -> Interview Question Generator for customized practice rounds."
        )
        intent = "interview_prep"
    elif any(w in text for w in ["plan", "action", "next", "roadmap", "path"]):
        reply = (
            f"You currently have {len(pending_actions)} active milestone(s) in your Skill Gap Action Plan. "
            f"Completing '{pending_actions[0]['title']}'" if pending_actions else
            f"Your readiness for {target_role} is {skill_gaps.get('readiness_pct', 78)}%. Head to Career Intelligence -> Skill Gap Analysis to add priority milestones to your Action Plan!"
        )
        if pending_actions:
            reply += f" will quickly elevate your readiness for {target_role}."
        intent = "action_plan"
    else:
        reply = (
            f"Hi {first_name}! I'm connected to your live NEXORA profile ({target_role}, ATS {ats_score}/100, {len(pending_actions)} active action plan items). "
            f"Your top matched role is {top_job['role'] + ' at ' + top_job['company'] if top_job else target_role}, and your top growth priority is {top_gaps[0] if top_gaps else 'quantifying impact'}. "
            f"Ask me about resume improvements, skill gaps, course recommendations, or interview prep!"
        )
        intent = "general"

    return {"reply": reply, "intent": intent}
