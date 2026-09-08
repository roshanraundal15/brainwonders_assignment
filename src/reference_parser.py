"""Parse the reference affidavit into a TemplateSchema that drives generation/eval."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schema import TemplateSchema

DEFAULT_SECTION_ORDER = [
    "forum_heading",
    "jurisdiction",
    "case_number",
    "cause_title",
    "affidavit_title",
    "deponent_clause",
    "numbered_paragraphs",
    "prayer",
    "jurat",
    "verification",
    "advocate_block",
]


def parse_reference(reference_path: str | Path, config: Dict[str, Any] | None = None) -> TemplateSchema:
    text = Path(reference_path).read_text(encoding="utf-8")
    config = config or {}

    sections = {
        "forum_heading": bool(re.search(r"IN THE HIGH COURT OF JUDICATURE AT", text)),
        "jurisdiction": bool(re.search(r"JURISDICTION", text)),
        "case_number": bool(re.search(r"NO\.\s*\d+\s*OF\s*\d{4}", text)),
        "cause_title": "VERSUS" in text,
        "affidavit_title": bool(
            re.search(r"AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO\.", text)
        ),
        "deponent_clause": bool(
            re.search(r"do hereby (solemnly affirm|swear and affirm) and state as under", text, re.I)
        ),
        "numbered_paragraphs": bool(re.search(r"(?m)^\s*1\.\s+", text)),
        "prayer": "PRAYER" in text,
        "jurat": ("DEPONENT" in text)
        and (("Solemnly affirmed" in text) or ("Sworn at" in text) or ("Sworn" in text)),
        "verification": "VERIFICATION" in text,
        "advocate_block": bool(re.search(r"Advocates? for the Respondent", text, re.I)),
    }

    body = text.split("PRAYER")[0]
    # count only after deponent clause
    marker = "state as under"
    if marker in body.lower():
        idx = body.lower().index(marker)
        body_only = body[idx:]
    else:
        body_only = body
    para_numbers = re.findall(r"(?m)^\s*(\d+)\.\s+\S", body_only)
    paragraph_count = len(para_numbers)

    m = re.search(r"paragraphs\s+(\d+)\s+to\s+(\d+)", text, re.I)
    verification_range = [int(m.group(1)), int(m.group(2))] if m else None

    if "solemnly affirm" in text.lower():
        verb_family = "affirm"
    elif "swear" in text.lower():
        verb_family = "swear"
    else:
        verb_family = None

    # Names that belong to the SAMPLE only — must not appear in generated output
    sample_forbidden = []
    for name in re.findall(r"\b([A-Z][a-z]+ [A-Z][a-z]+)\b", text):
        sample_forbidden.append(name)
    # also firm names on last lines
    for firm in re.findall(r"(?m)^([A-Z][A-Z &]+)$", text):
        if "HIGH COURT" not in firm and "JURISDICTION" not in firm and "PRAYER" not in firm:
            sample_forbidden.append(firm.title() if firm.isupper() else firm)

    blocklist_noise = {
        "Before Me", "On This", "Writ Petition", "High Court", "State Of",
        "Solemnly Affirmed", "Do Hereby", "Hon Ble", "Hon'ble Court",
    }
    sample_forbidden = sorted(
        {n for n in sample_forbidden if n not in blocklist_noise and len(n.split()) >= 2}
    )

    section_order = config.get("sections_in_order") or DEFAULT_SECTION_ORDER
    rules = config.get("rules") or {
        "prayer_lettered": True,
        "body_numbered": True,
        "one_paragraph_per_reply_point": True,
        "verification_range_must_match_body": True,
        "respondent_number_consistent": True,
        "organisation_uses_officer_form": True,
    }

    return TemplateSchema(
        document_type=config.get("document_type", "Affidavit in Reply"),
        sections_present=sections,
        sections_in_order=section_order,
        paragraph_count_in_reference=paragraph_count,
        verification_range_in_reference=verification_range,
        verb_family=verb_family,
        has_exhibit=bool(re.search(r"EXHIBIT", text, re.I)),
        has_advocate_block=sections["advocate_block"],
        prayer_lettered=bool(re.search(r"\(a\)", text)),
        sample_forbidden_names=sample_forbidden,
        rules=rules,
    )
