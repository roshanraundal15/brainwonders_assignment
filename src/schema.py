"""Shared data shapes: entities with source evidence, template schema, issues."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class Evidence:
    value: Any
    source: str
    location: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Deponent:
    name: str
    designation: str
    organisation: str
    address: str
    verification_verb: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CaseEntities:
    document_type: str
    court: str
    jurisdiction: str
    proceeding_type: str
    case_number: str
    year: str
    petitioner: str
    respondent_1: str
    respondent_2: str
    filed_on_behalf_of: str
    respondent_number: int
    deponent: Deponent
    reply_points: List[Dict[str, Any]]
    prayer: List[str]
    place: str
    date: str
    day_ordinal: str
    month: str
    year_full: str
    advocate_firm: str
    advocate_for: str
    exhibit_mark: str
    exhibit_description: str
    evidence: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def allowed_facts(self) -> Dict[str, Any]:
        """Ground-truth fact set for hallucination checks."""
        facts = {
            "petitioner": self.petitioner,
            "respondent_1": self.respondent_1,
            "respondent_2": self.respondent_2,
            "case_number": self.case_number,
            "year": self.year,
            "court": self.court,
            "jurisdiction": self.jurisdiction,
            "proceeding_type": self.proceeding_type,
            "deponent_name": self.deponent.name,
            "deponent_designation": self.deponent.designation,
            "deponent_organisation": self.deponent.organisation,
            "address": self.deponent.address,
            "place": self.place,
            "date": self.date,
            "advocate_firm": self.advocate_firm,
            "exhibit_mark": self.exhibit_mark,
            "exhibit_description": self.exhibit_description,
            "respondent_number": self.respondent_number,
        }
        bullets = []
        for p in self.reply_points:
            bullets.extend(p.get("bullets") or [])
        facts["reply_bullets"] = bullets
        facts["reply_titles"] = [p.get("title") for p in self.reply_points]
        return facts


@dataclass
class TemplateSchema:
    """Schema derived from the reference affidavit, not hard-coded per case."""

    document_type: str
    sections_present: Dict[str, bool]
    sections_in_order: List[str]
    paragraph_count_in_reference: int
    verification_range_in_reference: Optional[List[int]]
    verb_family: Optional[str]
    has_exhibit: bool
    has_advocate_block: bool
    prayer_lettered: bool
    sample_forbidden_names: List[str]
    rules: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
