import pytest

from app.config import Settings
from app.pipeline import build_service


@pytest.fixture()
def service(tmp_path):
    """A full service that uses only saved API responses (no internet, no key needed)."""
    return build_service(Settings(db_url=f"sqlite:///{tmp_path / 'test.sqlite'}", openai_api_key=None), replay_mode="replay")
