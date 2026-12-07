import os

import pytest

from app.config import Settings
from app.pipeline import build_service

# Normal runs use only saved API responses (no internet, no key). To fill in missing ones after
# changing prompts or cases, run: AV_RECORD=1 pytest   (needs OPENAI_API_KEY)
RECORD = os.getenv("AV_RECORD") == "1"


def make_service(tmp_path):
    return build_service(
        Settings(
            db_url=f"sqlite:///{tmp_path / 'test.sqlite'}",
            chroma_dir=tmp_path / "chroma",
            openai_api_key=Settings().openai_api_key if RECORD else None,
        ),
        replay_mode="auto" if RECORD else "replay",
    )


@pytest.fixture()
def service(tmp_path):
    return make_service(tmp_path)
