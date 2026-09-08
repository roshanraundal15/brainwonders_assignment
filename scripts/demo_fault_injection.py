"""Systematic fault-injection demo — proves the evaluator catches real failures."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pipeline import run_pipeline, load_config
from src.extract import extract_from_file
from src.generate import generate_affidavit_text
from src.evaluate import evaluate_document, render_report_markdown
from src.reference_parser import parse_reference

DATA = ROOT / "data"
OUT = ROOT / "outputs"


def corrupt(text: str, mode: str) -> str:
    if mode == "respondent":
        # title only -> inconsistency
        return text.replace(
            "AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO. 2",
            "AFFIDAVIT IN REPLY ON BEHALF OF RESPONDENT NO. 3",
            1,
        )
    if mode == "delete_para":
        # remove paragraph 4
        return re.sub(r"(?m)^4\.\s.*\n(?:.*\n)*?(?=^\d+\.\s|^PRAYER)", "", text, count=1)
    if mode == "verification":
        return re.sub(
            r"paragraphs 1 to \d+",
            "paragraphs 1 to 5",
            text,
            count=1,
        )
    if mode == "hallucination":
        return text.replace(
            "In the premises aforesaid",
            "I say that the Petitioner paid ₹5,00,000 on 12 March 2025. In the premises aforesaid",
            1,
        )
    return text


def main():
    print("=" * 60)
    print("FAULT INJECTION DEMO")
    print("=" * 60)

    clean = run_pipeline(outputs_dir=OUT / "clean")
    print("\n--- CLEAN DOCUMENT ---")
    print(f"Score: {clean['overall_score']}/100  Passed: {clean['validation_passed']}")

    config = load_config()
    template = parse_reference(DATA / "reference_affidavit.txt", config)
    entities = extract_from_file(DATA / "case_information_raw.txt")
    base_text = generate_affidavit_text(entities, template)

    modes = [
        ("respondent", "Change Respondent No. 2 → 3 in title"),
        ("delete_para", "Delete one reply paragraph"),
        ("verification", "Change verification range to 1–5"),
        ("hallucination", "Insert unsupported payment fact"),
    ]

    print("\n--- CORRUPTED RUNS ---")
    for mode, label in modes:
        broken = corrupt(base_text, mode)
        report = evaluate_document(broken, entities, template, config)
        status = "PASS" if report["validation_passed"] else "FAIL"
        print(f"\nTEST: {label}")
        print(f"  Status: {status}  Score: {report['overall_score']}/100  Issues: {len(report['issues'])}")
        for issue in report["issues"][:3]:
            print(f"  - [{issue['area']}/{issue['severity']}] {issue['message']}")

        out = OUT / f"fault_{mode}"
        out.mkdir(parents=True, exist_ok=True)
        (out / "broken.txt").write_text(broken, encoding="utf-8")
        (out / "evaluation_report.md").write_text(
            render_report_markdown(report, entities), encoding="utf-8"
        )

    print("\n" + "=" * 60)
    print("Clean score should be high; each fault should drop score / fail validation.")
    print("=" * 60)


if __name__ == "__main__":
    main()
