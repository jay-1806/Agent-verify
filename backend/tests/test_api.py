import pytest
from fastapi.testclient import TestClient

from app.api import main
from app.cases import load_cases

from .conftest import make_service


@pytest.fixture()
def client(tmp_path):
    service = make_service(tmp_path)
    app = main.create_app()
    app.dependency_overrides[main.get_service] = lambda: service
    return TestClient(app)


def test_health(client):
    assert client.get("/api/health").json()["ok"] is True


def test_list_cases(client):
    cases = client.get("/api/cases").json()
    assert len(cases) == len(load_cases()) and {"id", "team", "kind", "expected_outcome"} <= cases[0].keys()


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


def test_incidents_watchlist_and_export(client):
    client.post("/api/runs", json={"case_id": "support_bad_01"})
    incidents = client.get("/api/incidents").json()
    assert len(incidents) == 1 and incidents[0]["fault"] == "source"
    assert client.get(f"/api/incidents/{incidents[0]['id']}/export").json()["source_org"] == "Globex Partners"
    assert client.get("/api/watchlist").json()[0]["flagged"] is True
    assert client.get("/api/incidents/999").status_code == 404


def test_memory_endpoints_and_reset(client):
    client.post("/api/runs", json={"case_id": "support_bad_01"})
    client.post("/api/runs", json={"case_id": "mem_bad_01"})
    assert client.get("/api/memory/stats").json()["hits"] == 1
    assert len(client.get("/api/memory/cards").json()) == 1
    client.post("/api/demo/reset")
    assert client.get("/api/memory/cards").json() == []
    assert client.get("/api/incidents").json() == []


def test_review_queue_over_api(client):
    run = client.post("/api/runs", json={"case_id": "refund_bad_01"}).json()
    assert run["final_outcome"] == "ESCALATE" and run["review_id"]
    pending = client.get("/api/reviews?status=pending").json()
    assert len(pending) == 1 and pending[0]["id"] == run["review_id"]
    decided = client.post(f"/api/reviews/{run['review_id']}/decision", json={"decision": "reject", "note": "no"}).json()
    assert decided["status"] == "rejected"
    assert client.post(f"/api/reviews/{run['review_id']}/decision", json={"decision": "approve"}).status_code == 409
    assert client.post("/api/reviews/999/decision", json={"decision": "approve"}).status_code == 404
    assert client.post(f"/api/reviews/{run['review_id']}/decision", json={"decision": "x"}).status_code in (409, 422)


def test_compare_endpoint_runs_off_then_on(client):
    body = client.post("/api/compare", json={"case_id": "support_bad_01"}).json()
    assert body["off"]["executed"] is True and body["on"]["executed"] is False
    assert body["on"]["final_outcome"] == "BLOCK_AND_REPORT"


def test_eval_summary_endpoint(client):
    body = client.get("/api/eval/summary").json()
    assert body["cases"] == len(load_cases()) and body["variants"]["off"]["false_approvals"] > body["variants"]["full"]["false_approvals"]
