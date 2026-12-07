"""Settings. Everything can be overridden with environment variables."""

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]

# Lets people keep OPENAI_API_KEY in a .env file at the repo root. Real environment variables win.
load_dotenv(ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("AV_DATA_DIR", ROOT / "data")))
    # The "today" of the Acme demo world. Fixed so results never change between runs.
    as_of: date = field(default_factory=lambda: date.fromisoformat(os.getenv("AV_AS_OF", "2026-12-06")))
    openai_api_key: str | None = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY") or os.getenv("OPEN_AI_API_KEY")
    )
    db_url: str = field(
        default_factory=lambda: os.getenv("AV_DB_URL", f"sqlite:///{ROOT / 'data' / 'agent_verify.sqlite'}")
    )
    chroma_dir: Path = field(default_factory=lambda: Path(os.getenv("AV_CHROMA_DIR", ROOT / "data" / "chroma")))
    # auto = use saved responses first, call OpenAI on a miss (if a key exists) and save the result.
    # replay = saved responses only (no internet, no key). live = always call OpenAI.
    replay_mode: str = field(default_factory=lambda: os.getenv("AV_REPLAY_MODE", "auto"))
    agent_model: str = field(default_factory=lambda: os.getenv("AV_AGENT_MODEL", "gpt-5.4-mini"))
    decisions_model: str = "gpt-6-luna"


def get_settings() -> Settings:
    return Settings()
