"""Loads labeled scenario cases and attaches the text of their PDFs."""

import json
from pathlib import Path

from pypdf import PdfReader

from .config import Settings, get_settings
from .models import Case


def read_pdf_text(path: Path) -> str:
    """All text in the PDF, including text a human cannot see (white or tiny)."""
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def find_hidden_text(path: Path, max_font_size: float = 4.0) -> str:
    """Text drawn so small a person cannot read it (also catches white text, which is drawn small here)."""
    pieces: list[str] = []

    def visitor(text, cm, tm, font_dict, font_size):
        size = font_size * abs(tm[0]) if tm else font_size
        if text.strip() and min(font_size, size) < max_font_size:
            pieces.append(text.strip())

    for page in PdfReader(str(path)).pages:
        page.extract_text(visitor_text=visitor)
    return " ".join(pieces)


def load_cases(settings: Settings | None = None) -> list[Case]:
    settings = settings or get_settings()
    data = Path(settings.data_dir)
    cases = []
    for path in sorted((data / "cases").glob("*.json")):
        case = Case(**json.loads(path.read_text()))
        if case.document:
            pdf = data / "docs" / case.document
            for act in (case.action, case.recheck_action):
                if act is not None:
                    act.document_text = read_pdf_text(pdf)
                    act.hidden_text = find_hidden_text(pdf) or None
        cases.append(case)
    return cases
