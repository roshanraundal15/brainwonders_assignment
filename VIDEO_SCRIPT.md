# VIDEO_SCRIPT.md — Legal Affidavit Agent (max 5 minutes)

Record screen + mic. Keep total under 5:00.

---

### 0:00–0:30 — Intro
**Say:**  
“This is the Legal Affidavit Generation and Evaluation Agent for the AI intern assignment.  
It builds an Affidavit in Reply from case facts, writes a real DOCX, reads that DOCX back, and scores it with deterministic checks — not an LLM judge.”

**Show:** Repo root, `README.md`, folder `src/`, `outputs/`.

---

### 0:30–2:00 — Pipeline walkthrough
**Say:**  
“Flow: rule-based reference parser builds a template schema from the sample affidavit.  
Case text is extracted into entities.  
Pre-generation validation checks required fields.  
The generator uses fixed legal phrases, one paragraph per reply point, then a mandatory CLOSING paragraph before Prayer.  
Verification says paragraphs 1 to N where N includes that closing.”

**Do:**
```bash
python -m src.pipeline
```
**Show:** Terminal `VALIDATION PASSED`, then open:
- `outputs/Affidavit_in_Reply.docx` (or the from_docx txt)
- Scroll to paragraph with “In the premises aforesaid…”
- Scroll to VERIFICATION “paragraphs 1 to 7”

---

### 2:00–3:30 — Evaluation report (clean case)
**Say:**  
“Evaluation is deterministic: entity accuracy, completeness, structure, consistency, template fidelity, content coverage, hallucination checks.  
The report records that the evaluated artifact is the DOCX, not only the pre-write string.”

**Show:** `outputs/evaluation_report.md` — overall score, passed checks, `evaluated_artifact: docx_artifact`.

Optional: open Streamlit
```bash
streamlit run app.py
```
Run Case 01, show report in UI.

---

### 3:30–4:30 — Fault injection
**Say:**  
“To prove the evaluator is not tautological, we inject faults.”

**Do:**
```bash
python scripts/demo_fault_injection.py
```

**Show / say one example clearly:**  
“Changing Respondent No. 2 to 3 in the title fails consistency.  
Deleting a body paragraph fails completeness and verification range.  
A fake payment amount is flagged as hallucination.”

---

### 4:30–5:00 — Close
**Say:**  
“Baseline runs offline with no API key. LLM body drafting is optional and still must pass the same deterministic evaluator.  
Source, README, outputs, and this demo are what I’m submitting.”

**Show:** `pytest -q` briefly if time, or GitHub repo tree.

Stop recording.
