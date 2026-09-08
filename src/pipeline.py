"""End-to-end pipeline with validation pass/fail exit status."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from .extract import extract_from_file
from .generate import (
    generate_affidavit_text,
    generate_affidavit_docx,
    expected_body_count,
)
from .evaluate import evaluate_document, render_report_markdown
from .reference_parser import parse_reference
from .docx_io import extract_text_from_docx
from .schema import CaseEntities

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"
CONFIG = ROOT / "config" / "template_config.yaml"


def load_config() -> Dict[str, Any]:
    if CONFIG.exists():
        return yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}
    return {}


def pre_generation_validate(entities: CaseEntities) -> None:
    errors = []
    if not entities.case_number:
        errors.append("missing case_number")
    if not entities.petitioner:
        errors.append("missing petitioner")
    if not entities.respondent_1 or not entities.respondent_2:
        errors.append("missing respondent party names")
    if entities.respondent_number not in (1, 2, 3, 4, 5):
        errors.append(f"unexpected respondent_number={entities.respondent_number}")
    if not entities.reply_points:
        errors.append("no reply_points extracted")
    if not entities.deponent.name:
        errors.append("missing deponent name")
    if not entities.prayer:
        errors.append("missing prayer limbs")
    if errors:
        raise ValueError("Pre-generation validation failed: " + "; ".join(errors))


def _build_text_from_body(entities: CaseEntities, body: List[str], template) -> str:
    from .llm_draft import apply_llm_body_to_text

    base = generate_affidavit_text(entities, template)
    return apply_llm_body_to_text(base, body)


def run_pipeline(
    case_path: Optional[Path] = None,
    reference_path: Optional[Path] = None,
    outputs_dir: Optional[Path] = None,
    exit_on_fail: bool = False,
    use_llm: bool = True,
) -> Dict[str, Any]:
    case_path = Path(case_path or (DATA / "case_information_raw.txt"))
    reference_path = Path(reference_path or (DATA / "reference_affidavit.txt"))
    outputs_dir = Path(outputs_dir or OUTPUTS)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    config = load_config()
    template = parse_reference(reference_path, config)
    (outputs_dir / "template_schema.json").write_text(
        json.dumps(template.to_dict(), indent=2), encoding="utf-8"
    )

    entities = extract_from_file(case_path)
    entities_dict = entities.to_dict()
    (outputs_dir / "entities.json").write_text(
        json.dumps(entities_dict, indent=2), encoding="utf-8"
    )

    pre_generation_validate(entities)

    generation_mode = "rule_based"
    body_override: Optional[List[str]] = None
    text = generate_affidavit_text(entities, template)

    # Optional LLM drafting. Final gate = DOCX re-read + deterministic eval.
    if use_llm:
        try:
            from .llm_draft import draft_body_paragraphs

            llm_paras = draft_body_paragraphs(entities)
            if llm_paras:
                candidate_text = _build_text_from_body(entities, llm_paras, template)
                trial = evaluate_document(candidate_text, entities, template, config)
                if trial.get("validation_passed"):
                    text = candidate_text
                    body_override = llm_paras
                    generation_mode = "llm_draft_accepted"
                else:
                    generation_mode = "llm_draft_rejected_failed_eval"
                    log.info(
                        "LLM draft rejected by pre-docx eval (score=%s); keeping rule-based",
                        trial.get("overall_score"),
                    )
            else:
                generation_mode = "rule_based_llm_unavailable"
        except Exception as exc:
            generation_mode = f"rule_based_llm_error:{exc}"
            log.warning("LLM path error: %s", exc)

    (outputs_dir / "Affidavit_in_Reply.txt").write_text(text, encoding="utf-8")
    docx_path = outputs_dir / "Affidavit_in_Reply.docx"
    docx_error = None
    try:
        # DOCX follows the same body source as .txt:
        # llm_draft_accepted → body_override; otherwise rule-based body_paragraphs(entities).
        generate_affidavit_docx(
            entities,
            str(docx_path),
            template,
            body_override=body_override,
        )
    except Exception as exc:
        docx_path = None
        docx_error = str(exc)

    eval_text = text
    eval_source = "generated_text"
    if docx_path is not None and Path(docx_path).exists():
        try:
            eval_text = extract_text_from_docx(docx_path)
            eval_source = "docx_artifact"
            (outputs_dir / "Affidavit_in_Reply_from_docx.txt").write_text(
                eval_text, encoding="utf-8"
            )
        except Exception as exc:
            docx_error = (docx_error or "") + f" | docx re-read failed: {exc}"
            eval_source = "generated_text_fallback"

    report = evaluate_document(eval_text, entities, template, config)
    report["evaluated_artifact"] = eval_source

    # If LLM was provisionally accepted but DOCX re-eval fails, fall back to rule-based.
    if generation_mode == "llm_draft_accepted" and not report.get("validation_passed"):
        log.info("LLM draft failed DOCX re-eval; regenerating rule-based DOCX")
        generation_mode = "llm_draft_rejected_docx_reeval_failed"
        body_override = None
        text = generate_affidavit_text(entities, template)
        (outputs_dir / "Affidavit_in_Reply.txt").write_text(text, encoding="utf-8")
        try:
            generate_affidavit_docx(entities, str(docx_path), template, body_override=None)
            eval_text = extract_text_from_docx(docx_path)
            eval_source = "docx_artifact"
            (outputs_dir / "Affidavit_in_Reply_from_docx.txt").write_text(
                eval_text, encoding="utf-8"
            )
        except Exception as exc:
            docx_error = str(exc)
            eval_text = text
            eval_source = "generated_text_fallback"
        report = evaluate_document(eval_text, entities, template, config)
        report["evaluated_artifact"] = eval_source

    report["generation_mode"] = generation_mode
    report["expected_body_paragraphs"] = expected_body_count(entities)
    (outputs_dir / "evaluation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    md = render_report_markdown(report, entities)
    (outputs_dir / "evaluation_report.md").write_text(md, encoding="utf-8")

    result = {
        "text": text,
        "entities": entities_dict,
        "report": report,
        "template": template.to_dict(),
        "docx_path": str(docx_path) if docx_path else None,
        "docx_error": docx_error,
        "validation_passed": report["validation_passed"],
        "overall_score": report["overall_score"],
        "evaluated_artifact": report.get("evaluated_artifact", "generated_text"),
        "eval_text": eval_text,
        "outputs_dir": str(outputs_dir),
        "report_md": md,
        "generation_mode": generation_mode,
        "body_paragraph_count": report.get("body_paragraph_count"),
    }

    if report["validation_passed"]:
        print(f"VALIDATION PASSED  Score: {report['overall_score']}/100")
    else:
        print(f"VALIDATION FAILED  Score: {report['overall_score']}/100")
        print(f"{report['critical_issues']} critical issue(s). Document should not be submitted.")
        if exit_on_fail:
            sys.exit(1)
    return result


if __name__ == "__main__":
    run_pipeline(exit_on_fail=False)
