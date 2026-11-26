import textwrap
from typing import Any


def _pdf_escape(text: str) -> str:
    clean = (
        text.replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2022", "*")
        .replace("\u00b7", "|")
    )
    ascii_text = clean.encode("latin-1", errors="replace").decode("latin-1")
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_resume_pdf(resume: dict[str, Any]) -> bytes:
    """
    Generate a clean, multi-page capable, standards-compliant PDF 1.4 document
    for an ATS-friendly resume using built-in Helvetica / Helvetica-Bold fonts.
    """
    pages_ops: list[list[str]] = [[]]
    y = 748

    def new_page() -> None:
        nonlocal y
        pages_ops.append([])
        y = 748

    def ensure_space(needed: int = 24) -> None:
        if y - needed < 54:
            new_page()

    def draw_text(
        text: str,
        x: int = 54,
        size: int = 10,
        bold: bool = False,
        color: tuple[float, float, float] = (0.15, 0.22, 0.30),
        leading: int = 14,
        wrap_width: int = 88,
    ) -> None:
        nonlocal y
        font = "/F2" if bold else "/F1"
        lines = textwrap.wrap(text, width=wrap_width) or [""]
        for line in lines:
            ensure_space(leading)
            r, g, b = color
            pages_ops[-1].append(
                f"BT {font} {size} Tf {r:.3f} {g:.3f} {b:.3f} rg 1 0 0 1 {x} {y} Tm ({_pdf_escape(line)}) Tj ET"
            )
            y -= leading

    def draw_rule(color: tuple[float, float, float] = (0.82, 0.86, 0.90), width: float = 0.8) -> None:
        nonlocal y
        ensure_space(12)
        r, g, b = color
        pages_ops[-1].append(f"q {r:.3f} {g:.3f} {b:.3f} RG {width} w 54 {y + 4} m 558 {y + 4} l S Q")
        y -= 10

    def draw_section(title: str) -> None:
        nonlocal y
        ensure_space(34)
        y -= 6
        draw_text(title.upper(), x=54, size=10, bold=True, color=(0.32, 0.43, 0.51), leading=13, wrap_width=90)
        draw_rule((0.86, 0.90, 0.93), 0.7)

    # Header
    full_name = str(resume.get("full_name") or "Candidate").upper()
    target_role = str(resume.get("target_role") or "")
    contact_parts = [
        str(resume.get("email") or ""),
        str(resume.get("phone") or ""),
        str(resume.get("location") or ""),
    ]
    contact_line = "  |  ".join(p for p in contact_parts if p)

    draw_text(full_name, x=54, size=18, bold=True, color=(0.15, 0.22, 0.30), leading=22, wrap_width=55)
    if target_role:
        draw_text(target_role, x=54, size=11, bold=True, color=(0.32, 0.43, 0.51), leading=15, wrap_width=80)
    if contact_line:
        draw_text(contact_line, x=54, size=9, bold=False, color=(0.40, 0.48, 0.55), leading=13, wrap_width=95)
    draw_rule((0.32, 0.43, 0.51), 1.4)

    # Summary
    summary = str(resume.get("summary") or "").strip()
    if summary:
        draw_section("Professional Summary")
        draw_text(summary, x=54, size=10, bold=False, color=(0.22, 0.27, 0.33), leading=14, wrap_width=90)

    # Experience
    experience = resume.get("experience") or []
    if experience:
        draw_section("Experience")
        for exp in experience:
            role = str(exp.get("role") or "")
            company = str(exp.get("company") or "")
            dates = str(exp.get("dates") or "")
            title_line = f"{role} - {company}".strip(" -")
            if dates:
                title_line = f"{title_line} ({dates})"
            draw_text(title_line, x=54, size=10, bold=True, color=(0.15, 0.22, 0.30), leading=14, wrap_width=88)
            highlights = exp.get("highlights") or []
            if isinstance(highlights, str):
                highlights = [h.strip() for h in highlights.split("\n") if h.strip()]
            for h in highlights:
                draw_text(f"* {h}", x=64, size=9, bold=False, color=(0.25, 0.31, 0.38), leading=13, wrap_width=86)
            y -= 4

    # Projects
    projects = resume.get("projects") or []
    if projects:
        draw_section("Key Projects")
        for proj in projects:
            if isinstance(proj, dict):
                name = str(proj.get("name") or "Project")
                desc = str(proj.get("description") or "")
                draw_text(name, x=54, size=10, bold=True, color=(0.15, 0.22, 0.30), leading=13, wrap_width=88)
                if desc:
                    draw_text(desc, x=64, size=9, bold=False, color=(0.25, 0.31, 0.38), leading=13, wrap_width=86)
            else:
                draw_text(f"* {proj}", x=64, size=9, bold=False, color=(0.25, 0.31, 0.38), leading=13, wrap_width=86)

    # Education
    education = resume.get("education") or []
    if education:
        draw_section("Education")
        for edu in education:
            degree = str(edu.get("degree") or "")
            school = str(edu.get("school") or "")
            year = str(edu.get("year") or "")
            line = " - ".join(p for p in (degree, school, year) if p)
            draw_text(line, x=54, size=10, bold=False, color=(0.18, 0.24, 0.31), leading=14, wrap_width=88)

    # Skills
    skills = resume.get("skills") or []
    if skills:
        draw_section("Core Skills")
        draw_text(" | ".join(str(s) for s in skills), x=54, size=9, bold=False, color=(0.22, 0.28, 0.35), leading=14, wrap_width=92)

    # Assemble PDF objects
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font F1, 4: Font F2
    page_obj_ids: list[int] = []
    next_id = 5
    page_entries: list[tuple[int, int, bytes]] = []
    for ops in pages_ops:
        stream_data = "\n".join(ops).encode("latin-1", errors="replace")
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_obj_ids.append(page_id)
        page_entries.append((page_id, content_id, stream_data))

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_ids)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for page_id, content_id, stream_data in page_entries:
        objects.append(
            f"{page_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>\nendobj\n".encode("ascii")
        )
        objects.append(
            f"{content_id} 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)
