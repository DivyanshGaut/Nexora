import io
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import datetime
from typing import Any

from nlp.taxonomy import extract_skills, infer_role_family

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-\.]?)?(?:\(?\d{3}\)?[\s\-\.]?)\d{3}[\s\-\.]?\d{4}")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[A-Za-z0-9\-_]+|github\.com/[A-Za-z0-9\-_]+|[A-Za-z0-9\-]+\.(?:dev|io|design|com|me)/?[A-Za-z0-9\-_/]*)", re.IGNORECASE)
YEAR_RANGE_RE = re.compile(
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+)?((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+)?((?:19|20)\d{2}|present|current|now)",
    re.IGNORECASE,
)
EXP_MENTION_RE = re.compile(r"(\d{1,2})\s*\+?\s*years?\s+(?:of\s+)?(?:experience|exp|design|engineering|building|leading)", re.IGNORECASE)

SECTION_HEADERS = {
    "summary": {"summary", "professional summary", "profile", "about", "objective", "career summary", "executive summary"},
    "experience": {"experience", "work experience", "professional experience", "employment", "career history", "work history"},
    "education": {"education", "academic background", "academics", "qualifications"},
    "skills": {"skills", "core skills", "technical skills", "competencies", "expertise", "technologies", "tools"},
    "projects": {"projects", "key projects", "selected projects", "portfolio"},
    "certifications": {"certifications", "licenses", "awards", "achievements"},
}


def extract_text_from_pdf_bytes(data: bytes) -> str:
    # Try pypdf if available in environment
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        joined = "\n".join(pages).strip()
        if len(joined) > 40:
            return joined
    except Exception:
        pass

    # Pure-Python PDF text stream extractor (supports uncompressed and FlateDecode streams)
    text_chunks: list[str] = []
    streams = re.findall(rb"stream[\r\n]+(.*?)[\r\n]*endstream", data, re.DOTALL)
    for raw_stream in streams:
        decoded_stream = raw_stream
        try:
            decoded_stream = zlib.decompress(raw_stream)
        except Exception:
            pass
        try:
            text_str = decoded_stream.decode("latin-1", errors="ignore")
        except Exception:
            continue

        # Capture BT...ET blocks and extract Tj / TJ operators while preserving line breaks
        bt_blocks = re.findall(r"BT(.*?)ET", text_str, re.DOTALL)
        for block in bt_blocks:
            sub_lines = re.split(r"(?:\bT\*|\bTd\b|\bTD\b|\bTm\b|\'\")", block)
            for sub in sub_lines:
                literals = re.findall(r"\(((?:\\.|[^\\()])*)\)", sub)
                if literals:
                    cleaned = []
                    for lit in literals:
                        s = (
                            lit.replace("\\(", "(")
                            .replace("\\)", ")")
                            .replace("\\\\", "\\")
                            .replace("\\n", "\n")
                            .replace("\\r", " ")
                        )
                        cleaned.append(s)
                    line = " ".join(cleaned).strip() if len(cleaned) > 1 and all(len(c) > 3 for c in cleaned) else "".join(cleaned).strip()
                    if line:
                        text_chunks.append(line)

    result = "\n".join(text_chunks).strip()
    if result:
        return result

    # Fallback ASCII run extraction
    ascii_runs = re.findall(rb"[A-Za-z0-9@.,:;+\-/\(\) ]{6,}", data)
    filtered = [
        r.decode("ascii", errors="ignore").strip()
        for r in ascii_runs
        if not r.startswith((b"PDF-", b"FlateDecode", b"Type", b"Helvetica", b"MediaBox"))
    ]
    return "\n".join(filtered).strip()


def extract_text_from_docx_bytes(data: bytes) -> str:
    try:
        import docx  # type: ignore

        document = docx.Document(io.BytesIO(data))
        lines = [p.text.strip() for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    lines.append(row_text)
        return "\n".join(lines)
    except Exception:
        pass

    # Pure-Python DOCX XML extraction
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs: list[str] = []
        for p in root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            line = "".join(texts).strip()
            if line:
                paragraphs.append(line)
        return "\n".join(paragraphs)
    except Exception:
        return ""


def extract_text_from_file(filename: str, data: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".pdf") or data[:4] == b"%PDF":
        return extract_text_from_pdf_bytes(data)
    if lower.endswith(".docx") or data[:2] == b"PK":
        text = extract_text_from_docx_bytes(data)
        if text:
            return text
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(enc).strip()
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace").strip()


def estimate_experience_years(text: str) -> float:
    current_year = datetime.now().year
    intervals: list[tuple[int, int]] = []
    for start_str, end_str in YEAR_RANGE_RE.findall(text or ""):
        start = int(start_str)
        end = current_year if end_str.lower() in {"present", "current", "now"} else int(end_str)
        if 1980 <= start <= end <= current_year + 1:
            intervals.append((start, end))

    if intervals:
        intervals.sort()
        merged: list[tuple[int, int]] = [intervals[0]]
        for s, e in intervals[1:]:
            ps, pe = merged[-1]
            if s <= pe:
                merged[-1] = (ps, max(pe, e))
            else:
                merged.append((s, e))
        total_years = sum(max(1, e - s) for s, e in merged)
        return float(min(30, total_years))

    mentions = [int(m) for m in EXP_MENTION_RE.findall(text or "")]
    if mentions:
        return float(max(mentions))
    return 2.0


def _detect_section(line: str) -> str | None:
    normalized = re.sub(r"[:\-_|#*]+", "", line).strip().lower()
    if len(normalized) > 38:
        return None
    for section_key, aliases in SECTION_HEADERS.items():
        if normalized in aliases:
            return section_key
    return None


def parse_resume_text(raw_text: str, filename: str = "") -> dict[str, Any]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    email_match = EMAIL_RE.search(raw_text or "")
    phone_match = PHONE_RE.search(raw_text or "")
    links = list(dict.fromkeys(URL_RE.findall(raw_text or "")))

    full_name = ""
    target_role = ""
    location = ""

    header_lines = lines[:5]
    for ln in header_lines:
        if "@" in ln or PHONE_RE.search(ln) or "http" in ln.lower() or "linkedin.com" in ln.lower():
            # Check for location pipe like "New York, NY"
            for seg in re.split(r"[|•]", ln):
                seg_clean = seg.strip()
                if "," in seg_clean and "@" not in seg_clean and len(seg_clean) < 35:
                    location = seg_clean
            continue
        if not full_name and 2 <= len(ln.split()) <= 4 and not _detect_section(ln):
            full_name = ln.title() if ln.isupper() else ln
            continue
        if full_name and not target_role and len(ln.split()) <= 8 and not _detect_section(ln):
            if "," in ln and any(st in ln for st in ["CA", "NY", "TX", "WA", "Remote", "India", "UK", "USA"]):
                location = ln
            else:
                target_role = ln

    if not full_name and filename:
        stem = re.sub(r"\.[^.]+$", "", filename).replace("_", " ").replace("-", " ")
        full_name = " ".join(w.capitalize() for w in stem.split()[:3]) or "Candidate Profile"

    # Segment sections
    buckets: dict[str, list[str]] = {
        "summary": [],
        "experience": [],
        "education": [],
        "skills": [],
        "projects": [],
        "certifications": [],
        "other": [],
    }
    current_sec = "other"
    for ln in lines:
        sec = _detect_section(ln)
        if sec:
            current_sec = sec
            continue
        buckets[current_sec].append(ln)

    summary_text = " ".join(buckets["summary"]).strip()
    if not summary_text and len(buckets["other"]) > 2:
        summary_text = " ".join(
            ln for ln in buckets["other"][2:5] if "@" not in ln and not PHONE_RE.search(ln)
        ).strip()

    # Parse experience entries with wrapped-line continuation handling
    experience: list[dict[str, Any]] = []
    cur_exp: dict[str, Any] | None = None
    for ln in buckets["experience"]:
        is_bullet = ln.startswith(("-", "*", "•", "▪", "◦"))
        has_date = bool(YEAR_RANGE_RE.search(ln))
        starts_lower = bool(ln and ln[0].islower())
        has_separator = any(sep in ln for sep in ("|", "·", " - ", " — ", " – ", " @ "))
        is_header = (not is_bullet) and (not starts_lower) and (
            has_date or (has_separator and len(ln.split()) <= 12) or cur_exp is None
        )

        if is_header:
            if cur_exp:
                experience.append(cur_exp)
            date_match = YEAR_RANGE_RE.search(ln)
            dates = date_match.group(0) if date_match else ""
            title_part = YEAR_RANGE_RE.sub("", ln).strip(" |-·,()")
            parts = [p.strip() for p in re.split(r"\s*[|·@\-–—]\s*", title_part) if p.strip()]
            role_val = parts[0] if parts else title_part or "Specialist"
            comp_val = parts[1] if len(parts) > 1 else ""
            cur_exp = {"role": role_val, "company": comp_val, "dates": dates, "highlights": []}
        else:
            clean_bullet = ln.lstrip("-*•▪◦ ").strip()
            if not cur_exp:
                cur_exp = {"role": target_role or "Experience", "company": "Organization", "dates": "", "highlights": []}
            if clean_bullet:
                if not is_bullet and cur_exp["highlights"] and not cur_exp["highlights"][-1].endswith((".", "!", "?")):
                    cur_exp["highlights"][-1] = f"{cur_exp['highlights'][-1]} {clean_bullet}"
                else:
                    cur_exp["highlights"].append(clean_bullet)
    if cur_exp:
        experience.append(cur_exp)

    # Parse education
    education: list[dict[str, str]] = []
    for ln in buckets["education"]:
        yr = re.search(r"(19|20)\d{2}", ln)
        year_str = yr.group(0) if yr else ""
        cleaned = re.sub(r"(19|20)\d{2}", "", ln).strip(" |-·,")
        parts = [p.strip() for p in re.split(r"\s*[|·\-–]\s*", cleaned) if p.strip()]
        if parts:
            education.append({
                "degree": parts[0],
                "school": parts[1] if len(parts) > 1 else "",
                "year": year_str,
            })

    skills = extract_skills(raw_text)
    # Also grab explicit comma/pipe separated tokens in skills bucket if canonical missed any
    for ln in buckets["skills"]:
        for token in re.split(r"[,|•·/]+", ln):
            t = token.strip()
            if 2 <= len(t) <= 32 and t not in skills and ":" not in t:
                skills.append(t)
    skills = list(dict.fromkeys(skills))[:28]

    if not target_role:
        if experience and experience[0].get("role"):
            target_role = experience[0]["role"]
        else:
            target_role = infer_role_family(raw_text)

    exp_years = estimate_experience_years(raw_text)

    return {
        "full_name": full_name or "Candidate Profile",
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0) if phone_match else "",
        "location": location or "Remote",
        "links": links,
        "target_role": target_role,
        "summary": summary_text,
        "experience": experience,
        "education": education,
        "skills": skills,
        "projects": buckets["projects"][:4],
        "certifications": buckets["certifications"][:5],
        "experience_years": exp_years,
        "raw_text": raw_text,
    }


def resume_to_plain_text(resume: dict[str, Any]) -> str:
    if resume.get("raw_text") and len(str(resume.get("raw_text")).strip()) > 80 and not resume.get("experience"):
        return str(resume["raw_text"])

    lines: list[str] = []
    if resume.get("full_name"):
        lines.append(str(resume["full_name"]))
    if resume.get("target_role"):
        lines.append(str(resume["target_role"]))
    contact = " | ".join(
        str(x) for x in [resume.get("email"), resume.get("phone"), resume.get("location")] if x
    )
    if contact:
        lines.append(contact)
    if resume.get("summary"):
        lines.append("\nSUMMARY")
        lines.append(str(resume["summary"]))
    if resume.get("experience"):
        lines.append("\nEXPERIENCE")
        for exp in resume["experience"]:
            header = " | ".join(
                str(x) for x in [exp.get("role"), exp.get("company"), exp.get("dates")] if x
            )
            lines.append(header)
            highlights = exp.get("highlights") or []
            if isinstance(highlights, str):
                highlights = [h.strip() for h in highlights.split("\n") if h.strip()]
            for h in highlights:
                lines.append(f"- {h}")
    if resume.get("projects"):
        lines.append("\nPROJECTS")
        for p in resume["projects"]:
            if isinstance(p, dict):
                lines.append(f"- {p.get('name', '')}: {p.get('description', '')}")
            else:
                lines.append(f"- {p}")
    if resume.get("education"):
        lines.append("\nEDUCATION")
        for edu in resume["education"]:
            lines.append(
                " | ".join(str(x) for x in [edu.get("degree"), edu.get("school"), edu.get("year")] if x)
            )
    if resume.get("skills"):
        lines.append("\nSKILLS")
        lines.append(", ".join(str(s) for s in resume["skills"]))

    structured_text = "\n".join(lines).strip()
    raw = str(resume.get("raw_text") or "").strip()
    return structured_text if len(structured_text) >= len(raw) * 0.7 else raw
