"""Optional LLM body drafting (opt-in via GROQ_API_KEY). Evaluation stays deterministic."""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

from .generate import FIXED_PHRASES, closing_paragraph
from .schema import CaseEntities

log = logging.getLogger(__name__)

# llama-3.3-70b-versatile / llama-3.1-8b-instant deprecated on Groq free tier (2026-08-16)
DEFAULT_MODEL = os.getenv("GROQ_LLM_MODEL", "openai/gpt-oss-120b")


def _system_prompt() -> str:
    return (
        "You draft body paragraphs for an Affidavit in Reply filed before an Indian High Court.\n"
        "RULES:\n"
        "1. Use ONLY facts from the case JSON. Never invent names, dates, amounts, exhibits, or facts.\n"
        "2. Each paragraph must open with the fixed phrase for its move type, then weave in case bullets.\n"
        "3. One paragraph per reply point, numbered sequentially, then a mandatory CLOSING paragraph.\n"
        "4. Formal register: third-person self-reference (\"I say that...\"), no contractions.\n"
        "5. Output strict JSON only: {\"paragraphs\": [{\"number\": 1, \"move\": \"...\", \"text\": \"...\"}]}\n"
    )


def _user_prompt(entities: CaseEntities) -> str:
    payload = {
        "proceeding_type": entities.proceeding_type,
        "respondent_number": entities.respondent_number,
        "deponent": entities.deponent.to_dict(),
        "reply_points": entities.reply_points,
        "exhibit_mark": entities.exhibit_mark,
        "exhibit_description": entities.exhibit_description,
        "fixed_phrases": FIXED_PHRASES,
        "closing_required": closing_paragraph(entities),
    }
    return (
        "Draft body paragraphs (reply points + CLOSING) for this case.\n"
        f"CASE JSON:\n{json.dumps(payload, indent=2)}\n"
        "Return JSON with key paragraphs only."
    )


def draft_body_paragraphs(entities: CaseEntities) -> Optional[List[str]]:
    """
    Return list of body paragraph texts if LLM succeeds, else None.
    Caller must still run deterministic evaluation before accepting.
    """
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        log.info("LLM drafting skipped: GROQ_API_KEY not set")
        return None

    try:
        from groq import Groq
    except ImportError:
        log.warning("LLM drafting skipped: groq package not installed")
        return None

    try:
        client = Groq(api_key=api_key)
        completion = client.chat.completions.create(
            model=DEFAULT_MODEL,
            temperature=0.1,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _system_prompt()},
                {"role": "user", "content": _user_prompt(entities)},
            ],
        )
        raw = completion.choices[0].message.content or ""
        data = json.loads(raw)
        paras = data.get("paragraphs") or []
        texts: List[str] = []
        for item in sorted(paras, key=lambda x: int(x.get("number") or 0)):
            t = (item.get("text") or "").strip()
            if t:
                texts.append(t)
        # Ensure CLOSING is present
        closing = closing_paragraph(entities)
        if not any("premises aforesaid" in t.lower() for t in texts):
            texts.append(closing)
        if len(texts) < len(entities.reply_points or []) + 1:
            log.warning("LLM drafting incomplete paragraph count; falling back")
            return None
        return texts
    except Exception as exc:
        log.warning("LLM drafting failed (%s); falling back to rule-based generator", exc)
        return None


def apply_llm_body_to_text(base_text: str, llm_paras: List[str]) -> str:
    """Replace numbered body block in a full affidavit text with LLM paragraphs."""
    import re

    # Split at PRAYER
    if "PRAYER" not in base_text:
        return base_text
    head, tail = base_text.split("PRAYER", 1)
    # Remove existing numbered body after "state as under"
    marker = "state as under:"
    if marker in head.lower():
        # find case-insensitive
        idx = head.lower().index(marker)
        prefix = head[: idx + len(marker)]
    else:
        prefix = head
    body_block = "\n\n".join(f"{i}. {p}" for i, p in enumerate(llm_paras, start=1))
    # Fix verification range in tail
    body_count = len(llm_paras)
    tail = re.sub(
        r"paragraphs 1 to \d+",
        f"paragraphs 1 to {body_count}",
        tail,
        count=1,
    )
    return prefix.rstrip() + "\n\n" + body_block + "\n\nPRAYER" + tail
