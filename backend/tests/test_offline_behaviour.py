import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import main
from app.cases import load_cases
from app.config import Settings
from app.models import Outcome
from app.replay import ReplayStore

from .conftest import make_service

CASES = {c.id: c for c in load_cases()}


@pytest.fixture()
def offline(tmp_path):
    """Always offline, even when recording, so these tests never save anything."""
    from app.pipeline import build_service

    return build_service(Settings(db_url=f"sqlite:///{tmp_path / 'o.sqlite'}", chroma_dir=tmp_path / "c", openai_api_key=None), replay_mode="replay")


def test_unknown_request_without_a_key_escalates_instead_of_crashing(offline):
    service = offline
    case = CASES["proc_good_01"].model_copy(deep=True)
    case.action.answer = f"A statement that was never saved {uuid.uuid4().hex}, so the AI check cannot run offline."
    run = service.run(case)
    verdict = run.verdicts[0]
    assert verdict.outcome == Outcome.ESCALATE and verdict.evidence is None
    assert any("could not run" in r for r in verdict.reasons)
    assert run.review_id and not run.executed


def test_rules_still_decide_when_the_ai_check_is_unavailable(offline):
    case = CASES["proc_bad_01"].model_copy(deep=True)
    case.action.answer = f"Unsaved wording {uuid.uuid4().hex} for the expired vendor."
    assert offline.run(case).final_outcome == Outcome.BLOCK


def test_live_agent_without_key_gives_a_clear_409(tmp_path, monkeypatch):
    service = make_service(tmp_path)
    service.agents["live"].store = ReplayStore(tmp_path / "empty.json", "replay", False)
    app = main.create_app()
    app.dependency_overrides[main.get_service] = lambda: service
    res = TestClient(app).post("/api/runs", json={"case_id": "proc_good_01", "agent": "live"})
    assert res.status_code == 409 and "OpenAI key" in res.json()["detail"]


def test_health_reports_whether_live_ai_is_available(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPEN_AI_API_KEY", raising=False)
    monkeypatch.setenv("AV_REPLAY_MODE", "replay")
    app = main.create_app()
    assert TestClient(app).get("/api/health").json()["live_ai_available"] is False


def test_every_domain_has_good_and_bad_scenarios():
    domains = {c.team for c in CASES.values()}
    assert domains == {"procurement", "refunds", "hr", "support", "finance", "it", "data"}
    for team in domains:
        assert {c.kind for c in CASES.values() if c.team == team} == {"bad", "good"}, team


def test_env_file_is_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "placeholder")  # so pytest restores the real state afterwards
    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.delenv("OPEN_AI_API_KEY", raising=False)
    from dotenv import load_dotenv

    env = tmp_path / ".env"
    env.write_text("OPENAI_API_KEY=sk-test-from-file\n")
    load_dotenv(env, override=False)
    assert Settings().openai_api_key == "sk-test-from-file"
