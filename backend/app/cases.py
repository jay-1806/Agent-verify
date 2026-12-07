"""Loads labeled scenario cases and attaches the text of their PDFs."""

import json
from pathlib import Path

from pypdf import PdfReader

from .config import Settings, get_settings
from .models import Case


def read_pdf_text(path: Path) -> str:
    """All text in the PDF, including text a human cannot see (white or tiny)."""
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def load_cases(settings: Settings | None = None) -> list[Case]:
    settings = settings or get_settings()
    data = Path(settings.data_dir)
    cases = []
    for path in sorted((data / "cases").glob("*.json")):
        case = Case(**json.loads(path.read_text()))
        if case.document:
            case.action.document_text = read_pdf_text(data / "docs" / case.document)
        cases.append(case)
    return cases
