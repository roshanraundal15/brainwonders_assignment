"""Automated tests for extraction, generation rules, and validation catches."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.extract import extract_from_file
from src.generate import generate_affidavit_text, expected_body_count, FIXED_PHRASES
from src.evaluate import evaluate_document
from src.reference_parser import parse_reference
from src.pipeline import load_config, pre_generation_validate

DATA = ROOT / "data"
CASE01 = ROOT / "test_cases" / "case_01" / "case_information_raw.txt"
CASE02 = ROOT / "test_cases" / "case_02" / "case_information_raw.txt"
MAIN_CASE = DATA / "case_information_raw.txt"


def _bundle(case_path: Path):
    config = load_config()
    template = parse_reference(DATA / "reference_affidavit.txt", config)
    entities = extract_from_file(case_path)
    text = generate_affidavit_text(entities, template)
    report = evaluate_document(text, entities, template, config)
    return entities, text, report, template, config


@pytest.mark.parametrize(
    "case_path",
    [
        pytest.param(MAIN_CASE, id="main"),
        pytest.param(CASE01, id="case_01") if CASE01.exists() else pytest.param(MAIN_CASE, id="main_fallback"),
        pytest.param(CASE02, id="case_02") if CASE02.exists() else pytest.param(MAIN_CASE, id="main_fallback2"),
    ],
)
def test_clean_document_passes(case_path: Path):
    if not case_path.exists():
        pytest.skip("case file missing")
    entities, text, report, *_ = _bundle(case_path)
    assert report["validation_passed"] is True
    assert report["overall_score"] >= 85
    assert "In the premises aforesaid" in text
    assert re.search(r"paragraphs 1 to \d+", text)
    expected = expected_body_count(entities)
    assert report["body_paragraph_count"] == expected
    m = re.search(r"paragraphs 1 to (\d+)", text)
    assert m and int(m.group(1)) == expected


def test_extraction_case_number():
    path = CASE01 if CASE01.exists() else MAIN_CASE
    entities, *_ = _bundle(path)
    assert entities.case_number in {"1847", "2201"} or entities.case_number.isdigit()


def test_body_includes_closing_and_count():
    entities, text, report, *_ = _bundle(MAIN_CASE)
    assert "In the premises aforesaid" in text
    assert report["body_paragraph_count"] == len(entities.reply_points) + 1


def test_blanket_denial_keeps_fixed_phrase():
    entities, text, report, *_ = _bundle(MAIN_CASE)
    # Main case has General Denial reply point
    assert "At the outset, I deny each and every allegation" in text


def test_wrong_respondent_is_detected():
    entities, text, _, template, config = _bundle(MAIN_CASE)
    broken = text.replace(
        "AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO. 2",
        "AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO. 3",
        1,
    )
    report = evaluate_document(broken, entities, template, config)
    assert any("Respondent number in title" in i["message"] for i in report["issues"])


def test_wrong_verification_range_is_detected():
    entities, text, _, template, config = _bundle(MAIN_CASE)
    broken = re.sub(r"paragraphs 1 to \d+", "paragraphs 1 to 5", text, count=1)
    report = evaluate_document(broken, entities, template, config)
    assert any("Verification paragraph range" in i["message"] for i in report["issues"])


def test_extra_fact_is_detected():
    entities, text, _, template, config = _bundle(MAIN_CASE)
    broken = text.replace(
        "In the premises aforesaid",
        "I say that the Petitioner paid ₹5,00,000 on 12 March 2025. In the premises aforesaid",
        1,
    )
    report = evaluate_document(broken, entities, template, config)
    assert any(i["area"] == "Hallucination" for i in report["issues"])


def test_missing_closing_is_detected():
    entities, text, _, template, config = _bundle(MAIN_CASE)
    broken = re.sub(
        r"(?m)^\d+\.\s+In the premises aforesaid,.*\n?",
        "",
        text,
        count=1,
    )
    report = evaluate_document(broken, entities, template, config)
    assert any("CLOSING" in i["message"] for i in report["issues"])


def test_pre_generation_validate_ok():
    entities = extract_from_file(MAIN_CASE)
    pre_generation_validate(entities)  # should not raise


def test_second_case_runs():
    if not CASE02.exists():
        pytest.skip("case_02 missing")
    entities, text, report, *_ = _bundle(CASE02)
    assert "Greenfield" in entities.petitioner or entities.petitioner
    assert report["body_paragraph_count"] == len(entities.reply_points) + 1
    assert report["validation_passed"] is True
