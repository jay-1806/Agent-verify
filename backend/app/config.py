"""Settings. Everything can be overridden with environment variables."""

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("AV_DATA_DIR", ROOT / "data")))
    # The "today" of the Acme demo world. Fixed so results never change between runs.
    as_of: date = field(default_factory=lambda: date.fromisoformat(os.getenv("AV_AS_OF", "2026-12-06")))
    openai_api_key: str | None = field(default_factory=lambda: os.getenv("OPENAI_API_KEY"))


def get_settings() -> Settings:
    return Settings()
