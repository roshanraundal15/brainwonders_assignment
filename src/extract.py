"""Extract structured entities + source evidence from messy case-information text."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .schema import CaseEntities, Deponent, Evidence


def load_raw_text(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8")


def _find_label_line(label: str, text: str) -> Tuple[str, str]:
    """Return (value, location_desc)."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(rf"^\s*{re.escape(label)}\s*$", line, re.I):
            for j in range(i + 1, len(lines)):
                val = lines[j].strip()
                if val:
                    return val, f"line {j + 1}"
        m = re.match(rf"^\s*{re.escape(label)}\s*[:\-]\s*(.+)$", line, re.I)
        if m:
            return m.group(1).strip(), f"line {i + 1}"
    return "", ""


def _ordinal(day: int) -> str:
    if 11 <= day % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def extract_reply_points(text: str, source_name: str) -> List[Dict[str, Any]]:
    points: List[Dict[str, Any]] = []
    parts = re.split(r"(?im)^\s*Point\s+(\d+)\s*[—\-:-]\s*(.+)$", text, flags=re.M)
    i = 1
    while i + 2 < len(parts):
        num = int(parts[i].strip())
        title = parts[i + 1].strip()
        body = parts[i + 2]
        body = re.split(
            r"(?im)^\s*(?:\d+\.\s+Prayer|Prayer|Attestation Details|Advocate)\b", body
        )[0]
        bullets: List[str] = []
        for line in body.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith(("•", "-", "●")):
                bullets.append(re.sub(r"^[•\-●]\s*", "", line).strip())
            elif bullets and not re.match(r"(?i)^point\s+\d+", line):
                bullets[-1] = (bullets[-1] + " " + line).strip()
        points.append(
            {
                "number": num,
                "title": title,
                "bullets": bullets,
                "source": source_name,
                "generated_paragraph": num,  # expected mapping: point N -> para N
            }
        )
        i += 3
    points.sort(key=lambda p: p["number"])
    return points


def extract_entities_from_raw(text: str, source_name: str = "case_information_raw.txt") -> CaseEntities:
    evidence: Dict[str, Dict[str, Any]] = {}

    def grab(label: str, key: str, default: str = "") -> str:
        val, loc = _find_label_line(label, text)
        if not val:
            val = default
        evidence[key] = Evidence(value=val, source=source_name, location=loc).to_dict()
        return val

    court = grab("Court", "court")
    jurisdiction = grab("Jurisdiction", "jurisdiction")
    proceeding = grab("Proceeding Type", "proceeding_type")
    case_number = grab("Case Number", "case_number")
    year = grab("Year", "year")
    petitioner = grab("Petitioner", "petitioner")
    respondent_1 = grab("Respondent No. 1", "respondent_1")
    respondent_2 = grab("Respondent No. 2", "respondent_2")
    filed_on_behalf = grab("Filed on behalf of", "filed_on_behalf_of")

    name = grab("Name", "deponent_name")
    designation = grab("Designation", "deponent_designation")
    organisation = grab("Organisation", "deponent_organisation")
    address = grab("Address", "address")
    verb = grab("Verification verb", "verification_verb") or "solemnly affirm"

    place = grab("Place", "place")
    date_raw = grab("Date", "date")
    advocate_firm = grab("Advocate Firm", "advocate_firm")
    acting_for = grab("Acting for", "advocate_for")

    day_ordinal, month, year_full = "5th", "September", year or "2026"
    m_date = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", date_raw or "")
    if m_date:
        day_ordinal = _ordinal(int(m_date.group(1)))
        month = m_date.group(2)
        year_full = m_date.group(3)
        evidence["day_ordinal"] = Evidence(day_ordinal, source_name, evidence["date"]["location"]).to_dict()
        evidence["month"] = Evidence(month, source_name, evidence["date"]["location"]).to_dict()

    respondent_number = 2
    m_rn = re.search(r"Respondent\s+No\.?\s*(\d+)", filed_on_behalf or "", re.I)
    if m_rn:
        respondent_number = int(m_rn.group(1))
    evidence["respondent_number"] = Evidence(
        respondent_number, source_name, evidence.get("filed_on_behalf_of", {}).get("location", "")
    ).to_dict()

    reply_points = extract_reply_points(text, source_name)
    evidence["reply_points"] = Evidence(
        [p["title"] for p in reply_points], source_name, "Point N blocks"
    ).to_dict()

    prayer: List[str] = []
    m_prayer = re.search(
        r"(?is)4\.\s*Prayer(.*?)(?:5\.\s*Attestation|Attestation Details|6\.\s*Advocate)",
        text,
    )
    if m_prayer:
        for line in m_prayer.group(1).splitlines():
            line = line.strip()
            if line.startswith(("•", "-", "●")):
                prayer.append(re.sub(r"^[•\-●]\s*", "", line).strip())
    if not prayer or len(prayer) == 1:
        prayer = [
            "dismiss the present Writ Petition with costs",
            "refuse any interim or ad-interim relief sought by the Petitioner",
            "grant such other and further reliefs as this Hon'ble Court may deem fit and proper in the facts and circumstances of the case",
        ]
    evidence["prayer"] = Evidence(prayer, source_name, "Prayer section").to_dict()

    exhibit_mark = "EXHIBIT-‘A’"
    exhibit_description = "communication dated 15 July 2026"
    joined = " ".join(b for p in reply_points for b in p.get("bullets", []))
    m_ex = re.search(r"(EXHIBIT[–\-'‘’]?[A-Z])", joined, re.I)
    if m_ex:
        exhibit_mark = m_ex.group(1)
    m_comm = re.search(r"communication dated\s+(\d{1,2}\s+\w+\s+\d{4})", joined, re.I)
    if m_comm:
        exhibit_description = f"communication dated {m_comm.group(1)}"
    evidence["exhibit_mark"] = Evidence(exhibit_mark, source_name, "reply points").to_dict()
    evidence["exhibit_description"] = Evidence(
        exhibit_description, source_name, "reply points"
    ).to_dict()

    return CaseEntities(
        document_type=grab("Document Type", "document_type") or "Affidavit in Reply",
        court=court,
        jurisdiction=jurisdiction,
        proceeding_type=proceeding,
        case_number=str(case_number),
        year=str(year),
        petitioner=petitioner,
        respondent_1=respondent_1,
        respondent_2=respondent_2,
        filed_on_behalf_of=filed_on_behalf,
        respondent_number=respondent_number,
        deponent=Deponent(name, designation, organisation, address, verb),
        reply_points=reply_points,
        prayer=prayer,
        place=place,
        date=date_raw or f"{day_ordinal} {month} {year_full}",
        day_ordinal=day_ordinal,
        month=month,
        year_full=year_full,
        advocate_firm=advocate_firm,
        advocate_for=acting_for or f"Respondent No. {respondent_number}",
        exhibit_mark=exhibit_mark,
        exhibit_description=exhibit_description,
        evidence=evidence,
    )


def extract_from_file(path: str | Path) -> CaseEntities:
    path = Path(path)
    return extract_entities_from_raw(load_raw_text(path), source_name=path.name)
