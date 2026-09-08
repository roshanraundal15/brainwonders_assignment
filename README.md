# Legal Affidavit Generation & Evaluation Agent

Builds an Affidavit in Reply from supplied case facts, guided by a **template schema parsed from the reference affidavit** (rule-based structure parser — regex/heuristics, not general document understanding), then validates the output with deterministic checks.

Not a legal research tool. Facts are given. Focus is extraction, structure, generation and evaluation.

---

## Pipeline

```text
reference_affidavit.txt
        ↓
 Rule-based Reference Parser  →  Template Schema
        ↓
case_information_raw.txt
        ↓
 Entity Extraction (+ source evidence)
        ↓
 Pre-generation validation (required fields)
        ↓
 Generator (fixed phrases + one para per reply point + CLOSING)
        ↓  (optional: LLM body draft if GROQ_API_KEY set — must pass same evaluator)
 Write Affidavit_in_Reply.docx
        ↓
 Read DOCX back → evaluate re-extracted text
        ↓
 Affidavit + evaluation report
```

---

## Setup

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
# source venv/bin/activate
pip install -r requirements.txt
```

Optional LLM body drafting: set `GROQ_API_KEY` in `.env` (copy from `.env.example`).  
Baseline generation and evaluation run **fully offline** without a key.

---

## Run

```bash
# main case
python -m src.pipeline

# Streamlit UI (works with zero env vars)
streamlit run app.py

# fault-injection demo (clean vs 4 corrupted variants)
python scripts/demo_fault_injection.py

# second case
python -c "from src.pipeline import run_pipeline; run_pipeline(case_path='test_cases/case_02/case_information_raw.txt', outputs_dir='outputs/case_02')"

# automated tests
pytest -q
```

### Validation exit status

```text
VALIDATION PASSED  Score: 100/100
```

or:

```text
VALIDATION FAILED  Score: 82/100
3 critical issue(s). Document should not be submitted.
```

---

## Design notes

**Rule-based generation is the default.** It is offline-reliable, uses fixed legal phrases from the format guide, and keeps evaluation fully deterministic (no LLM-as-judge on the affidavit itself). That separation is intentional: generation may optionally use an LLM for body wording, but acceptance always goes through the same rule-based evaluator.

**Optional LLM drafting** (`src/llm_draft.py`) activates only when `GROQ_API_KEY` is set. The model must return strict JSON paragraphs using only case facts and the fixed-phrase table. Default model: `openai/gpt-oss-120b` (Groq). Any LLM draft that fails deterministic evaluation is discarded and the rule-based text is kept.

**DOCX is the evaluated artifact.** The pipeline writes `.docx`, reads it back, and scores the re-extracted text (`evaluated_artifact: docx_artifact`).

**CLOSING paragraph** is always appended after reply points before PRAYER. Verification range matches body count (reply points + CLOSING).

---

## Outputs (commit these)

| File | Purpose |
|------|---------|
| `outputs/Affidavit_in_Reply.docx` | Generated affidavit |
| `outputs/Affidavit_in_Reply_from_docx.txt` | Text re-read from DOCX |
| `outputs/evaluation_report.md` | Scored report + issues |
| `outputs/entities.json` | Extracted entities |

---

## Deployment (manual — TODO)

Streamlit baseline works with no secrets:

```bash
streamlit run app.py
```

To publish (e.g. Streamlit Community Cloud):

1. Push this repo to GitHub (include `outputs/`).
2. Create app at https://share.streamlit.io pointing at `app.py`.
3. Do **not** put API keys in the public README; use Streamlit secrets only if enabling LLM draft.
4. Paste the real public URL into this README only after it exists.

Video: see `VIDEO_SCRIPT.md`. Add the recording link here only after the file is uploaded.

---

## Tests

```bash
pytest -q
```

Covers clean pass (main + case_02), CLOSING presence, blanket-denial fixed phrase, wrong respondent, bad verification range, hallucination injection, missing CLOSING.
