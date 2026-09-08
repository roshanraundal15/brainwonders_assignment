"""Streamlit UI for Legal Affidavit Generation & Evaluation Agent."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.pipeline import run_pipeline

ROOT = Path(__file__).resolve().parent

st.set_page_config(page_title="Legal Affidavit Agent", page_icon="📄", layout="wide")
st.title("Legal Document Generation & Evaluation Agent")
st.caption(
    "Rule-based reference structure parser → extract case facts with evidence → "
    "generate DOCX → re-read DOCX → deterministic validation."
)

case_options = {
    "Case 01 (MMRDA / Sunrise Housing)": {
        "case": ROOT / "data" / "case_information_raw.txt",
        "out": ROOT / "outputs" / "case_01",
    },
    "Case 02 (MHADA / Greenfield Estates)": {
        "case": ROOT / "test_cases" / "case_02" / "case_information_raw.txt",
        "out": ROOT / "outputs" / "case_02",
    },
}
choice = st.selectbox("Case pack", list(case_options.keys()))
case_path = case_options[choice]["case"]
out_dir = case_options[choice]["out"]

if st.button("Generate + Evaluate", type="primary"):
    with st.spinner("reference → extract → generate DOCX → re-read → evaluate"):
        result = run_pipeline(case_path=case_path, outputs_dir=out_dir)
    st.session_state["result"] = result
    st.session_state["selected_case"] = choice

result = st.session_state.get("result")
if result:
    report = result["report"]
    if report["validation_passed"]:
        st.success(
            f"VALIDATION PASSED — {report['overall_score']}/100 "
            f"(evaluated: {result.get('evaluated_artifact', 'n/a')})"
        )
    else:
        st.error(
            f"VALIDATION FAILED — {report['overall_score']}/100 "
            f"({report['critical_issues']} critical issues) "
            f"(evaluated: {result.get('evaluated_artifact', 'n/a')})"
        )

    t1, t2, t3, t4 = st.tabs(["Affidavit", "Evaluation", "Checks", "Template schema"])
    with t1:
        # Show text re-read from DOCX when available
        st.text(result.get("eval_text") or result.get("text") or "")
        if result.get("docx_path"):
            st.caption(f"DOCX: {result['docx_path']}")
    with t2:
        # Always use the report from this run's result, not a hardcoded path
        md = result.get("report_md")
        if md:
            st.markdown(md)
        else:
            st.json(report)
    with t3:
        for c in report.get("checks", []):
            mark = "✓" if c["passed"] else "✗"
            st.write(f"{mark} **{c['dimension']}** — {c['description']}")
            if not c["passed"]:
                st.caption(
                    f"expected: {c.get('expected')} | actual: {c.get('actual')} | "
                    f"severity: {c.get('severity')} | source: {c.get('source')}"
                )
    with t4:
        st.json(result.get("template") or {})
