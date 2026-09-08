"""Generate affidavit from CaseEntities + TemplateSchema (reference-driven)."""

from __future__ import annotations

import os
import re
from typing import List, Tuple

from .schema import CaseEntities, TemplateSchema

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass


# Fixed phrases from the format guide (Part 4 / Part 7). Case content is appended, never substituted.
FIXED_PHRASES = {
    "IDENTITY_AND_PERUSAL": (
        "I say that I am the {respondent_role} in the above {proceeding_type} and am well "
        "acquainted with the facts and circumstances of the case. I have perused the Petition "
        "and the documents annexed thereto and am competent to affirm this Affidavit in Reply."
    ),
    "BLANKET_DENIAL": (
        "At the outset, I deny each and every allegation, contention and submission made in the "
        "{proceeding_type}, save and except those specifically admitted herein. I say that the "
        "{proceeding_type} is misconceived, devoid of merits and is liable to be dismissed in limine."
    ),
    "PRELIMINARY_POSITION": (
        "I say that {lead_in}. The action complained of has been taken strictly in accordance with "
        "law and after following due procedure. No legal, constitutional or fundamental right of "
        "the Petitioner has been infringed."
    ),
    "SUBSTANTIVE_ANSWER": "With reference to {allegation}, I say that {answer}.",
    "CLOSING": (
        "In the premises aforesaid, I say that the {proceeding_type} deserves to be dismissed with costs."
    ),
}


def _cap(s: str) -> str:
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


def _join_bullets(bullets: List[str]) -> str:
    clauses = []
    for b in bullets:
        b = re.sub(r"\s+", " ", b).strip()
        if not b:
            continue
        if not b.endswith("."):
            b += "."
        clauses.append(b)
    return _cap(" ".join(clauses))


def _classify_move(point: dict, index: int) -> str:
    title = (point.get("title") or "").lower()
    if index == 0 or "identity" in title or "perusal" in title or "competent" in title:
        if index == 0:
            return "IDENTITY_AND_PERUSAL"
    if "general denial" in title or "blanket" in title or title.strip() == "denial":
        return "BLANKET_DENIAL"
    if "preliminary" in title:
        return "PRELIMINARY_POSITION"
    return "SUBSTANTIVE_ANSWER"


def _formal_paragraph(point: dict, entities: CaseEntities, index: int) -> Tuple[str, str]:
    """Return (move_type, paragraph_text). Fixed phrase opens; case bullets follow."""
    n = entities.respondent_number
    dep = entities.deponent
    pt = entities.proceeding_type
    bullets = [b.strip() for b in (point.get("bullets") or []) if b and b.strip()]
    move = _classify_move(point, index)
    body = _join_bullets(bullets)

    exhibit = ""
    low = body.lower()
    if ("exhibit" in low or "annexed" in low) and entities.exhibit_mark.lower() not in low:
        exhibit = (
            f" Hereto annexed and marked as {entities.exhibit_mark} is a copy of the "
            f"{entities.exhibit_description}."
        )

    if move == "IDENTITY_AND_PERUSAL":
        role = f"{dep.designation} of the Respondent No.{n}"
        fixed = FIXED_PHRASES["IDENTITY_AND_PERUSAL"].format(
            respondent_role=role,
            proceeding_type=pt,
        )
        extra = f" {body}{exhibit}" if body else ""
        return move, f"{fixed}{extra}".strip()

    if move == "BLANKET_DENIAL":
        fixed = FIXED_PHRASES["BLANKET_DENIAL"].format(proceeding_type=pt)
        # Append case-specific denial detail after the fixed phrase — do not replace it.
        extra = f" {body}" if body else ""
        return move, f"{fixed}{extra}".strip()

    if move == "PRELIMINARY_POSITION":
        lead = body.rstrip(".") if body else (
            f"the present {pt} is misconceived and devoid of merits"
        )
        # Avoid double-stating if bullets already cover procedure language
        fixed = FIXED_PHRASES["PRELIMINARY_POSITION"].format(lead_in=lead[0].lower() + lead[1:] if lead else lead)
        return move, fixed.strip()

    # SUBSTANTIVE_ANSWER
    title = (point.get("title") or "the contentions raised").strip()
    allegation = title if title.lower().startswith(("the ", "paragraph")) else f"the contentions under the head '{title}'"
    answer = body if body else "the contentions under this head are dealt with herein."
    # Prefer natural "I say that {answer}" style while keeping substantive framing
    text = f"With reference to {allegation}, I say that {answer[0].lower() + answer[1:] if answer else answer}{exhibit}"
    return move, text.strip()


def closing_paragraph(entities: CaseEntities) -> str:
    return FIXED_PHRASES["CLOSING"].format(proceeding_type=entities.proceeding_type)


def body_paragraphs(entities: CaseEntities) -> List[str]:
    """One paragraph per reply point, then mandatory CLOSING before PRAYER."""
    points = entities.reply_points or []
    paras: List[str] = []
    for i, p in enumerate(points):
        _, text = _formal_paragraph(p, entities, i)
        paras.append(text)
    paras.append(closing_paragraph(entities))
    return paras


def body_paragraphs_with_moves(entities: CaseEntities) -> List[Tuple[str, str]]:
    points = entities.reply_points or []
    out: List[Tuple[str, str]] = []
    for i, p in enumerate(points):
        out.append(_formal_paragraph(p, entities, i))
    out.append(("CLOSING", closing_paragraph(entities)))
    return out


def expected_body_count(entities: CaseEntities) -> int:
    """Reply points + mandatory CLOSING paragraph."""
    return len(entities.reply_points or []) + 1


def generate_affidavit_text(entities: CaseEntities, template: TemplateSchema | None = None) -> str:
    """Build document following template section order when provided."""
    n = entities.respondent_number
    dep = entities.deponent
    body = body_paragraphs(entities)
    body_count = len(body)

    if template and template.verb_family == "swear":
        jurat_verb = "Sworn"
    else:
        jurat_verb = (
            "Solemnly affirmed"
            if dep.verification_verb.lower().strip() == "solemnly affirm"
            else "Sworn"
        )

    lines: List[str] = []
    lines += [entities.court, "", entities.jurisdiction, ""]
    lines += [f"{entities.proceeding_type} NO. {entities.case_number} OF {entities.year}", ""]
    lines += [entities.petitioner, "...Petitioner", "", "VERSUS", ""]
    lines += [f"1. {entities.respondent_1}", "...Respondent No.1", ""]
    lines += [f"2. {entities.respondent_2}", "...Respondent No.2", ""]
    lines += [f"AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO. {n}", ""]
    lines += [
        f"I, {dep.name}, {dep.designation} of {dep.organisation}, having office at "
        f"{dep.address}, the {dep.designation} of the Respondent No.{n} above named, "
        f"do hereby {dep.verification_verb} and state as under:",
        "",
    ]
    for i, para in enumerate(body, start=1):
        lines += [f"{i}. {para}", ""]

    lines += ["PRAYER", ""]
    lines.append("I therefore respectfully pray that this Hon'ble Court may be pleased to:")
    letters = ["(a)", "(b)", "(c)", "(d)", "(e)"]
    for i, item in enumerate(entities.prayer):
        if i == len(entities.prayer) - 1:
            lines.append(f"{letters[i]} {item}.")
        elif i == len(entities.prayer) - 2:
            lines.append(f"{letters[i]} {item}; and")
        else:
            lines.append(f"{letters[i]} {item};")
    lines.append("")
    lines += [
        f"{jurat_verb} at {entities.place}",
        f"On this {entities.day_ordinal} day of {entities.month} {entities.year_full}",
        "",
        "Before Me",
        "DEPONENT",
        "",
        "VERIFICATION",
        "",
        f"I, {dep.name}, the Deponent above named, do hereby verify that the contents of "
        f"paragraphs 1 to {body_count} and the Prayer above are true and correct to my "
        f"knowledge and belief and that nothing material has been concealed therefrom.",
        "",
        f"Verified at {entities.place} on this {entities.day_ordinal} day of "
        f"{entities.month} {entities.year_full}.",
        "",
        "DEPONENT",
        "",
        entities.advocate_firm,
        f"Advocates for the {entities.advocate_for}.",
        "",
    ]
    return "\n".join(lines)


def generate_affidavit_docx(
    entities: CaseEntities,
    out_path: str,
    template: TemplateSchema | None = None,
    body_override: list | None = None,
) -> str:
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT

    # When body_override is provided (accepted LLM draft), use it for numbered body only.
    if body_override:
        text_lines_body = [str(x).strip() for x in body_override if str(x).strip()]
    else:
        text_lines_body = body_paragraphs(entities)
    n = entities.respondent_number
    dep = entities.deponent
    body_count = len(text_lines_body)
    jurat_verb = (
        "Solemnly affirmed"
        if dep.verification_verb.lower().strip() == "solemnly affirm"
        else "Sworn"
    )

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(1)
        sec.bottom_margin = Inches(1)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)

    def center_bold(s: str):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(s)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)

    def left(s: str, bold: bool = False):
        p = doc.add_paragraph()
        r = p.add_run(s)
        r.bold = bold
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
        return p

    def cause(left_t: str, tag: str):
        p = doc.add_paragraph()
        p.paragraph_format.tab_stops.add_tab_stop(Inches(6.0), WD_TAB_ALIGNMENT.RIGHT)
        r1 = p.add_run(left_t)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(12)
        r2 = p.add_run("\t" + tag)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(12)

    def numbered(num: int, s: str):
        p = doc.add_paragraph()
        # Body paragraphs are justified per format guidance
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        rn = p.add_run(f"{num}. ")
        rn.bold = True
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(12)
        rb = p.add_run(s)
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(12)

    def prayer_item(label: str, s: str):
        p = doc.add_paragraph()
        rl = p.add_run(f"{label} ")
        rl.bold = True
        rl.font.name = "Times New Roman"
        rl.font.size = Pt(12)
        rt = p.add_run(s)
        rt.font.name = "Times New Roman"
        rt.font.size = Pt(12)

    center_bold(entities.court)
    center_bold(entities.jurisdiction)
    center_bold(f"{entities.proceeding_type} NO. {entities.case_number} OF {entities.year}")
    doc.add_paragraph()
    cause(entities.petitioner, "...Petitioner")
    center_bold("VERSUS")
    cause(f"1. {entities.respondent_1}", "...Respondent No.1")
    cause(f"2. {entities.respondent_2}", "...Respondent No.2")
    doc.add_paragraph()
    center_bold(f"AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO. {n}")
    doc.add_paragraph()
    left(
        f"I, {dep.name}, {dep.designation} of {dep.organisation}, having office at "
        f"{dep.address}, the {dep.designation} of the Respondent No.{n} above named, "
        f"do hereby {dep.verification_verb} and state as under:"
    )
    doc.add_paragraph()
    for i, para in enumerate(text_lines_body, start=1):
        numbered(i, para)
    doc.add_paragraph()
    center_bold("PRAYER")
    left("I therefore respectfully pray that this Hon'ble Court may be pleased to:")
    letters = ["(a)", "(b)", "(c)", "(d)", "(e)"]
    for i, item in enumerate(entities.prayer):
        if i == len(entities.prayer) - 1:
            prayer_item(letters[i], f"{item}.")
        elif i == len(entities.prayer) - 2:
            prayer_item(letters[i], f"{item}; and")
        else:
            prayer_item(letters[i], f"{item};")
    doc.add_paragraph()
    left(f"{jurat_verb} at {entities.place}")
    left(f"On this {entities.day_ordinal} day of {entities.month} {entities.year_full}")
    left("Before Me")
    p = left("DEPONENT", bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    doc.add_paragraph()
    center_bold("VERIFICATION")
    left(
        f"I, {dep.name}, the Deponent above named, do hereby verify that the contents of "
        f"paragraphs 1 to {body_count} and the Prayer above are true and correct to my "
        f"knowledge and belief and that nothing material has been concealed therefrom."
    )
    left(
        f"Verified at {entities.place} on this {entities.day_ordinal} day of "
        f"{entities.month} {entities.year_full}."
    )
    p = left("DEPONENT", bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    doc.add_paragraph()
    left(entities.advocate_firm, bold=True)
    left(f"Advocates for the {entities.advocate_for}.")
    doc.save(out_path)
    return out_path
