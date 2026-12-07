import pytest
from fastapi.testclient import TestClient

from app.api import main
from app.config import Settings
from app.pipeline import build_service


@pytest.fixture()
def client(tmp_path):
    service = build_service(Settings(db_url=f"sqlite:///{tmp_path / 'api.sqlite'}", openai_api_key=None), replay_mode="replay")
    app = main.create_app()
    app.dependency_overrides[main.get_service] = lambda: service
    return TestClient(app)


def test_health(client):
    assert client.get("/api/health").json()["ok"] is True


def test_list_cases(client):
    cases = client.get("/api/cases").json()
    assert len(cases) == 10 and {"id", "team", "kind", "expected_outcome"} <= cases[0].keys()


def test_run_blocks_bad_case(client):
    body = client.post("/api/runs", json={"case_id": "proc_bad_01"}).json()
    assert body["final_outcome"] == "BLOCK" and body["executed"] is False


def test_run_with_verification_off_executes(client):
    body = client.post("/api/runs", json={"case_id": "proc_bad_01", "verify": False}).json()
    assert body["executed"] is True and "approved" in body["tool_result"]["message"]


def test_unknown_case_404(client):
    assert client.post("/api/runs", json={"case_id": "nope"}).status_code == 404


def test_audit_trail_and_verification(client):
    client.post("/api/runs", json={"case_id": "refund_good_01"})
    assert client.get("/api/audit").json()
    assert client.get("/api/audit/verify").json()["ok"] is True


def test_verify_endpoint_does_not_execute(client):
    case = client.get("/api/cases/refund_bad_01").json()
    verdict = client.post("/api/verify", json={"action": case["action"]}).json()
    assert verdict["outcome"] == "ESCALATE"
