"""Deterministic evaluation with individual checks, severity, evidence, pass/fail."""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple

from .schema import CaseEntities, TemplateSchema


@dataclass
class CheckResult:
    id: str
    dimension: str
    description: str
    passed: bool
    severity: str  # critical | major | minor | info
    expected: str = ""
    actual: str = ""
    source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _count_body_paragraphs(text: str) -> int:
    body = text.split("PRAYER")[0]
    marker = "state as under:"
    lower = body.lower()
    if marker in lower:
        body = body[lower.index(marker) + len(marker) :]
    return len(re.findall(r"(?m)^\s*(\d+)\.\s+\S", body))


def _verification_range(text: str) -> Tuple[Optional[int], Optional[int]]:
    m = re.search(
        r"contents of paragraphs\s+(\d+)\s+to\s+(\d+)\s+and the Prayer",
        text,
        flags=re.I,
    )
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))


def evaluate_document(
    text: str,
    entities: CaseEntities,
    template: TemplateSchema | None = None,
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    config = config or {}
    severity_penalty = (config.get("scoring") or {}).get("severity") or {
        "critical": 15,
        "major": 8,
        "minor": 2,
    }
    weights = (config.get("scoring") or {}).get("weights") or {
        "entity_accuracy": 0.15,
        "completeness": 0.15,
        "structure": 0.15,
        "consistency": 0.20,
        "template_fidelity": 0.10,
        "content_coverage": 0.10,
        "hallucination": 0.15,
    }
    critical_areas = set(
        (config.get("critical_issue_areas") or ["Hallucination", "Consistency", "Entity accuracy"])
    )

    checks: List[CheckResult] = []
    ev = entities.evidence or {}

    def src(key: str) -> str:
        e = ev.get(key) or {}
        if not e:
            return "extracted entities"
        loc = e.get("location") or ""
        return f"{e.get('source', '')} {loc}".strip()

    def add(cid, dim, desc, passed, severity="major", expected="", actual="", source=""):
        checks.append(
            CheckResult(cid, dim, desc, passed, severity, expected, actual, source)
        )

    # ----- Entity accuracy -----
    entity_map = {
        "court": entities.court,
        "jurisdiction": entities.jurisdiction,
        "case_number": entities.case_number,
        "year": entities.year,
        "petitioner": entities.petitioner,
        "respondent_1": entities.respondent_1,
        "respondent_2": entities.respondent_2,
        "deponent_name": entities.deponent.name,
        "deponent_designation": entities.deponent.designation,
        "place": entities.place,
        "advocate_firm": entities.advocate_firm,
    }
    for key, val in entity_map.items():
        ok = bool(val) and val in text
        add(
            f"entity_{key}",
            "Entity accuracy",
            f"{key.replace('_', ' ').title()} matches case information",
            ok,
            "critical" if key in {"petitioner", "respondent_2", "case_number"} else "major",
            expected=str(val),
            actual="found" if ok else "missing",
            source=src(key if key != "deponent_name" else "deponent_name"),
        )
    add(
        "entity_exhibit",
        "Entity accuracy",
        "Exhibit reference present",
        "EXHIBIT" in text.upper(),
        "major",
        expected=entities.exhibit_mark,
        actual="found" if "EXHIBIT" in text.upper() else "missing",
        source=src("exhibit_mark"),
    )

    # ----- Structure (template-driven) -----
    section_tests = {
        "forum_heading": entities.court in text,
        "jurisdiction": entities.jurisdiction in text,
        "case_number_line": f"NO. {entities.case_number} OF {entities.year}" in text,
        "cause_title": "VERSUS" in text and entities.petitioner in text,
        "affidavit_title": "AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO." in text,
        "deponent_clause": "state as under" in text.lower(),
        "numbered_paragraphs": bool(re.search(r"(?m)^\s*1\.\s+", text)),
        "prayer": "PRAYER" in text,
        "jurat": "DEPONENT" in text and ("Solemnly affirmed" in text or "Sworn" in text),
        "verification": "VERIFICATION" in text,
        "advocate_block": entities.advocate_firm in text,
    }
    if template:
        for sec, expected_present in template.sections_present.items():
            if not expected_present:
                continue
            # map to our tests where possible
            key = {
                "forum_heading": "forum_heading",
                "jurisdiction": "jurisdiction",
                "case_number": "case_number_line",
                "cause_title": "cause_title",
                "affidavit_title": "affidavit_title",
                "deponent_clause": "deponent_clause",
                "numbered_paragraphs": "numbered_paragraphs",
                "prayer": "prayer",
                "jurat": "jurat",
                "verification": "verification",
                "advocate_block": "advocate_block",
            }.get(sec)
            if key and key in section_tests:
                add(
                    f"structure_{sec}",
                    "Structure",
                    f"Required section present: {sec}",
                    section_tests[key],
                    "critical" if sec in {"verification", "prayer", "affidavit_title"} else "major",
                    expected="present",
                    actual="present" if section_tests[key] else "missing",
                    source="reference template schema",
                )
    else:
        for k, ok in section_tests.items():
            add(f"structure_{k}", "Structure", f"Section: {k}", ok, "major")

    # ----- Completeness -----
    body_count = _count_body_paragraphs(text)
    expected_points = len(entities.reply_points)
    # Reply points + mandatory CLOSING paragraph before PRAYER
    expected_body = expected_points + 1
    add(
        "complete_prayer_a",
        "Completeness",
        "Prayer limb (a) present",
        "(a)" in text,
        "major",
    )
    add(
        "complete_prayer_b",
        "Completeness",
        "Prayer limb (b) present",
        "(b)" in text,
        "minor",
    )
    add(
        "complete_prayer_c",
        "Completeness",
        "Prayer limb (c) present",
        "(c)" in text,
        "minor",
    )
    add(
        "complete_one_para_per_point",
        "Completeness",
        "One body paragraph per reply point plus mandatory CLOSING",
        body_count == expected_body,
        "critical",
        expected=str(expected_body),
        actual=str(body_count),
        source="reply_points schema + CLOSING requirement",
    )
    has_closing = bool(
        re.search(
            r"In the premises aforesaid,\s*I say that the .+ deserves to be dismissed with costs",
            text,
            re.I,
        )
    )
    add(
        "complete_closing_move",
        "Completeness",
        "Body paragraph sequence ends with CLOSING move",
        has_closing,
        "critical",
        expected="CLOSING paragraph before PRAYER",
        actual="present" if has_closing else "missing",
        source="format Part 7",
    )
    has_blanket = bool(
        re.search(
            r"At the outset,\s*I deny each and every allegation,\s*contention and submission",
            text,
            re.I,
        )
    )
    # Only require blanket fixed phrase when a general-denial style reply point exists
    needs_blanket = any(
        "general denial" in (p.get("title") or "").lower()
        or "blanket" in (p.get("title") or "").lower()
        for p in (entities.reply_points or [])
    )
    if needs_blanket:
        add(
            "fidelity_blanket_denial_phrase",
            "Template Fidelity",
            "BLANKET_DENIAL opens with fixed denial phrase",
            has_blanket,
            "critical",
            expected="At the outset, I deny each and every allegation...",
            actual="present" if has_blanket else "missing/replaced",
            source="format fixed-phrase table",
        )
    add(
        "complete_deponent_address",
        "Completeness",
        "Deponent address present",
        entities.deponent.address.split(",")[0] in text,
        "minor",
        source=src("address"),
    )

    # ----- Consistency -----
    title_m = re.search(
        r"AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO\.\s*(\d+)", text, re.I
    )
    title_n = int(title_m.group(1)) if title_m else None
    add(
        "consistent_respondent_title",
        "Consistency",
        "Respondent number in title matches case",
        title_n == entities.respondent_number,
        "critical",
        expected=str(entities.respondent_number),
        actual=str(title_n),
        source=src("respondent_number"),
    )
    v_from, v_to = _verification_range(text)
    add(
        "consistent_verification_range",
        "Consistency",
        "Verification paragraph range matches body count",
        v_from == 1 and v_to == body_count,
        "critical",
        expected=f"1 to {body_count}",
        actual=f"{v_from} to {v_to}",
        source="VERIFICATION block",
    )
    add(
        "consistent_officer_form",
        "Consistency",
        "Organisation deponent uses officer form (not 'I am the Respondent')",
        not bool(re.search(r"I am the Respondent No\.\s*\d+", text)),
        "major",
        source="format rule",
    )
    # body refs to wrong respondent numbers (allow 1 and expected)
    body_refs = [int(x) for x in re.findall(r"Respondent No\.?\s*(\d+)", text, flags=re.I)]
    bad = sorted({x for x in body_refs if x not in {1, entities.respondent_number}})
    add(
        "consistent_respondent_body",
        "Consistency",
        "No unexpected respondent numbers in body",
        len(bad) == 0,
        "critical",
        expected=f"only 1 and {entities.respondent_number}",
        actual=str(bad) if bad else "ok",
    )

    # ----- Template fidelity -----
    add(
        "fidelity_prayer_lettered",
        "Template fidelity",
        "Prayer uses lettered limbs (a)(b)(c)",
        "(a)" in text and not re.search(r"PRAYER\s*\n\s*1\.", text),
        "major",
        source="reference template",
    )
    add(
        "fidelity_versus",
        "Template fidelity",
        "VERSUS present in cause title",
        "VERSUS" in text,
        "major",
    )
    add(
        "fidelity_deponent_label",
        "Template fidelity",
        "DEPONENT label present",
        "DEPONENT" in text,
        "minor",
    )
    add(
        "fidelity_verb_agreement",
        "Template fidelity",
        "Jurat verb agrees with deponent verb",
        ("solemnly affirm" in text.lower() and "Solemnly affirmed" in text)
        or ("sworn" in text.lower()),
        "major",
    )
    if template and template.prayer_lettered:
        add(
            "fidelity_ref_prayer_style",
            "Template fidelity",
            "Matches reference prayer lettering style",
            "(a)" in text,
            "minor",
            source="reference schema",
        )

    # ----- Content coverage -----
    body_region = text.split("PRAYER")[0]
    if "state as under:" in body_region.lower():
        body_region = body_region.lower().split("state as under:")[-1]
    else:
        body_region = body_region.lower()
    for point in entities.reply_points:
        title = point.get("title") or f"point {point.get('number')}"
        bullets = " ".join(point.get("bullets") or []).lower()
        tokens = []
        for phrase in [
            "perused",
            "deny",
            "denies",
            "misconceived",
            "redevelopment",
            "housing",
            "without authority",
            "exhibit",
            "communication",
            "15 july",
            "2 august",
            "2026",
        ]:
            if phrase in bullets or phrase in (point.get("title") or "").lower():
                tokens.append(phrase)
        ok = (not tokens) or any(t in body_region for t in tokens)
        add(
            f"coverage_point_{point.get('number')}",
            "Content coverage",
            f"Reply point reflected in body: {title}",
            ok,
            "major",
            expected=", ".join(tokens) or "n/a",
            actual="matched" if ok else "not found",
            source=f"{point.get('source', '')} → paragraph {point.get('generated_paragraph', '')}",
        )

    # ----- Hallucination: allowed-fact set -----
    allowed = entities.allowed_facts()
    allowed_text = " ".join(
        str(v) for k, v in allowed.items() if k not in {"reply_bullets", "reply_titles"}
    )
    allowed_text += " " + " ".join(allowed.get("reply_bullets") or [])
    allowed_lower = allowed_text.lower()

    # sample forbidden names from template
    forbidden = list((template.sample_forbidden_names if template else []) or [])
    # always block known sample parties from the pack
    forbidden += [
        "Arjun Mehta",
        "Rohan Deshpande",
        "Mehta & Kulkarni",
        "3147",
        "CIVIL APPELLATE JURISDICTION",
    ]
    # don't forbid if they happen to be in the current case facts
    forbidden = [f for f in forbidden if f and f.lower() not in allowed_lower]

    for name in sorted(set(forbidden)):
        hit = name in text
        add(
            f"hallucination_forbidden_{re.sub(r'[^a-zA-Z0-9]+', '_', name)[:40]}",
            "Hallucination",
            f"Sample-only / unsupported name absent: {name}",
            not hit,
            "critical",
            expected="absent",
            actual="FOUND" if hit else "absent",
            source="reference sample vs allowed facts",
        )

    # money/date patterns not in allowed facts
    for amt in re.findall(r"₹\s*[\d,]+|\bRs\.?\s*[\d,]+", text):
        ok = amt.lower() in allowed_lower or amt in allowed_text
        add(
            f"hallucination_amount_{amt[:20]}",
            "Hallucination",
            f"Amount claim supported by case facts: {amt}",
            ok,
            "critical",
            expected="in allowed facts",
            actual=amt,
            source="allowed fact set",
        )

    # classification summary for report
    unsupported = [c for c in checks if c.dimension == "Hallucination" and not c.passed]

    # ----- Score by dimension -----
    dims = [
        "Entity accuracy",
        "Completeness",
        "Structure",
        "Consistency",
        "Template fidelity",
        "Content coverage",
        "Hallucination",
    ]
    dim_scores: Dict[str, float] = {}
    for dim in dims:
        subset = [c for c in checks if c.dimension == dim]
        if not subset:
            dim_scores[dim] = 100.0
        else:
            dim_scores[dim] = round(100.0 * sum(1 for c in subset if c.passed) / len(subset), 1)

    # severity-adjusted overall from base 100
    base = 100.0
    deductions = 0
    for c in checks:
        if c.passed:
            continue
        deductions += severity_penalty.get(c.severity, 5)
    severity_score = max(0.0, round(base - deductions, 1))

    weight_map = {
        "Entity accuracy": weights.get("entity_accuracy", 0.15),
        "Completeness": weights.get("completeness", 0.15),
        "Structure": weights.get("structure", 0.15),
        "Consistency": weights.get("consistency", 0.20),
        "Template fidelity": weights.get("template_fidelity", 0.10),
        "Content coverage": weights.get("content_coverage", 0.10),
        "Hallucination": weights.get("hallucination", 0.15),
    }
    weighted = round(sum(dim_scores[d] * weight_map[d] for d in dims), 1)
    # blend weighted + severity (favor catching critical faults)
    overall = round(0.6 * weighted + 0.4 * severity_score, 1)

    failed = [c for c in checks if not c.passed]
    critical_failed = [
        c for c in failed if c.severity == "critical" or c.dimension in critical_areas
    ]
    validation_passed = len(critical_failed) == 0 and overall >= 85

    return {
        "overall_score": overall,
        "weighted_score": weighted,
        "severity_score": severity_score,
        "scores": dim_scores,
        "checks": [c.to_dict() for c in checks],
        "checks_run": len(checks),
        "checks_passed": sum(1 for c in checks if c.passed),
        "issues": [
            {
                "area": c.dimension,
                "message": c.description,
                "severity": c.severity,
                "expected": c.expected,
                "actual": c.actual,
                "source": c.source,
            }
            for c in failed
        ],
        "body_paragraph_count": body_count,
        "expected_reply_points": expected_points,
        "verification_range": {"from": v_from, "to": v_to},
        "validation_passed": validation_passed,
        "critical_issues": len(critical_failed),
        "unsupported_facts": len(unsupported),
        "scoring_method": (
            "Each dimension = % of its checks passed. Overall blends weighted dimension "
            "scores (60%) with severity-penalty score from 100 (40%). "
            f"Penalties: critical -{severity_penalty.get('critical', 15)}, "
            f"major -{severity_penalty.get('major', 8)}, minor -{severity_penalty.get('minor', 2)}. "
            "Validation FAILED if any critical issue remains or overall < 85."
        ),
    }


def render_report_markdown(report: Dict[str, Any], entities: CaseEntities | None = None) -> str:
    lines: List[str] = []
    status = "VALIDATION PASSED" if report["validation_passed"] else "VALIDATION FAILED"
    lines += [
        f"# Evaluation Report — {status}",
        "",
        f"**Overall score:** {report['overall_score']}/100",
        f"**Checks run:** {report['checks_run']}  |  **Passed:** {report['checks_passed']}",
        f"**Critical issues:** {report['critical_issues']}",
        f"**Evaluated artifact:** {report.get('evaluated_artifact', 'generated_text')}",
        "",
    ]
    if report["validation_passed"]:
        lines.append("Document cleared the validation gate.")
    else:
        lines.append("Document should **not** be submitted until critical issues are fixed.")
    lines += ["", "## Scores by dimension", "", "| Dimension | Score |", "|---|---|"]
    for k, v in report["scores"].items():
        lines.append(f"| {k} | {v}/100 |")
    lines += ["", "## Individual checks", ""]
    for c in report["checks"]:
        mark = "✓" if c["passed"] else "✗"
        lines.append(f"- {mark} **[{c['dimension']}]** {c['description']}")
        if not c["passed"]:
            lines.append(
                f"  - expected: `{c.get('expected','')}` | actual: `{c.get('actual','')}` | "
                f"severity: {c.get('severity')} | source: {c.get('source','')}"
            )
    lines += ["", "## Issues detected", ""]
    if not report["issues"]:
        lines.append("None.")
    else:
        for i, issue in enumerate(report["issues"], 1):
            lines.append(
                f"{i}. **[{issue['area']}/{issue['severity']}]** {issue['message']} "
                f"(expected: {issue.get('expected')}, actual: {issue.get('actual')}, "
                f"source: {issue.get('source')})"
            )
    if entities and entities.evidence:
        lines += ["", "## Evidence mapping (sample)", ""]
        for key in ["case_number", "petitioner", "respondent_2", "deponent_name", "respondent_number"]:
            e = entities.evidence.get(key)
            if not e:
                continue
            lines.append(
                f"- **{key}**: `{e.get('value')}` — source: {e.get('source')} {e.get('location')}"
            )
    lines += ["", "## How the score is calculated", "", report["scoring_method"], ""]
    return "\n".join(lines)
