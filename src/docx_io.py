"""Read plain text back from a generated .docx artifact."""

from __future__ import annotations

from pathlib import Path


def extract_text_from_docx(path: str | Path) -> str:
    """Extract paragraph text from a DOCX file in document order."""
    from docx import Document

    doc = Document(str(path))
    lines = []
    for p in doc.paragraphs:
        lines.append(p.text)
    # Keep blank lines so section boundaries stay visible for regex checks
    return "\n".join(lines)
