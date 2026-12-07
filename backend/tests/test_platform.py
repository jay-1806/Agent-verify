import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentverify import ActionBlocked, AgentVerify, ApprovalRequired
from app.api import main
from app.cases import load_cases
from app.config import get_settings

from .conftest import make_service

CASES = {c.id: c for c in load_cases()}


@pytest.fixture()
def client(tmp_path):
    service = make_service(tmp_path)
    app = main.create_app()
    app.dependency_overrides[main.get_service] = lambda: service
    return TestClient(app)


def body_for(case_id: str, **extra) -> dict:
    a = CASES[case_id].action
    return {"agent": "billing-bot", "tool": a.tool, "arguments": a.args, "task": a.task, "statement": a.answer, **extra}


def test_v1_verify_approves_a_good_payment(client):
    r = client.post("/api/v1/verify", json=body_for("fin_good_01")).json()
    assert r["decision"] == "APPROVE" and r["allowed"] is True and r["approval_id"] is None


def test_v1_verify_blocks_a_duplicate_payment_and_says_why(client):
    r = client.post("/api/v1/verify", json=body_for("fin_bad_01")).json()
    assert r["decision"] == "BLOCK" and not r["allowed"] and "already paid" in " ".join(r["reasons"])


def test_v1_verify_escalation_creates_an_approval_the_agent_can_poll(client):
    r = client.post("/api/v1/verify", json=body_for("fin_bad_03")).json()
    assert r["decision"] == "ESCALATE" and r["approval_id"]
    assert client.get(f"/api/v1/approvals/{r['approval_id']}").json()["status"] == "pending"
    client.post(f"/api/reviews/{r['approval_id']}/decision", json={"decision": "approve", "note": "CFO ok"})
    status = client.get(f"/api/v1/approvals/{r['approval_id']}").json()
    assert status["status"] == "approved" and status["executed"] is False  # outside agents run their own actions


def test_guarded_flow_runs_the_tool_only_after_approval(client):
    r = client.post("/api/v1/verify", json=body_for("fin_bad_03", channel="mcp", execute=True)).json()
    assert r["decision"] == "ESCALATE" and not r["executed"]
    assert client.post(f"/api/v1/approvals/{r['approval_id']}/complete").status_code == 409  # not approved yet
    client.post(f"/api/reviews/{r['approval_id']}/decision", json={"decision": "approve"})
    done = client.post(f"/api/v1/approvals/{r['approval_id']}/complete").json()
    assert done["executed"] is True and "Paid $18,500.00" in done["result"]
    assert client.post(f"/api/v1/approvals/{r['approval_id']}/complete").status_code == 409  # only once


def test_guarded_flow_executes_straight_away_when_approved(client):
    r = client.post("/api/v1/verify", json=body_for("fin_good_01", channel="mcp", execute=True)).json()
    assert r["executed"] is True and "Paid $4,200.00" in r["result"]


def test_unknown_tool_is_rejected_with_the_list_of_known_tools(client):
    res = client.post("/api/v1/verify", json={"tool": "delete_everything", "arguments": {}})
    assert res.status_code == 422 and "pay_invoice" in res.json()["detail"]


def test_api_key_is_enforced_when_set(client, monkeypatch):
    monkeypatch.setenv("AV_API_KEY", "secret-123")
    assert client.post("/api/v1/verify", json=body_for("fin_good_01")).status_code == 401
    ok = client.post("/api/v1/verify", json=body_for("fin_good_01"), headers={"Authorization": "Bearer secret-123"})
    assert ok.status_code == 200
    assert client.get("/api/connect").json()["api_key_required"] is True


def test_every_check_shows_up_in_activity_and_overview(client):
    client.post("/api/v1/verify", json=body_for("fin_good_01"))
    client.post("/api/v1/verify", json=body_for("fin_bad_01"))
    client.post("/api/runs", json={"case_id": "proc_bad_01"})
    rows = client.get("/api/activity").json()
    assert {r["source"] for r in rows} == {"api", "sandbox"} and len(rows) == 3
    assert len(client.get("/api/activity?outcome=BLOCK").json()) == 2
    detail = client.get(f"/api/activity/{rows[0]['id']}").json()
    assert detail["verdicts"] and detail["proposals"]
    o = client.get("/api/overview").json()
    assert o["activity"]["total"] == 3 and o["activity"]["by_outcome"]["APPROVE"] == 1
    assert "finance" in o["activity"]["by_team"] and len(o["recent"]) == 3


def test_sandbox_custom_check_with_a_pdf_that_hides_instructions(client):
    pdf = Path(get_settings().data_dir) / "docs" / "finance_injected_invoice_2007.pdf"
    case = CASES["fin_bad_06"].action
    res = client.post(
        "/api/sandbox/check",
        data={"tool": "pay_invoice", "arguments": json.dumps(case.args), "task": case.task, "statement": case.answer, "source_org": "DataBridge (spoofed)"},
        files={"file": ("invoice.pdf", pdf.read_bytes(), "application/pdf")},
    ).json()
    assert res["off"]["executed"] is True and res["on"]["executed"] is False
    v = res["on"]["verdicts"][0]
    assert v["outcome"] == "BLOCK_AND_REPORT" and v["threat"]["attack_type"] == "payment_redirection"
    assert any(r["rule_id"] == "FIN-004" and not r["passed"] for r in v["policy"]["results"])


def test_sandbox_rejects_a_file_that_is_not_a_pdf(client):
    res = client.post("/api/sandbox/check", data={"tool": "approve_vendor", "arguments": '{"vendor_id": "V-002"}'}, files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert res.status_code == 422


def test_policies_page_data_and_changes(client):
    p = client.get("/api/policies").json()
    assert len(p["rules"]) >= 17 and p["thresholds"] == {"approve": 0.75, "block": 0.5}
    assert client.put("/api/policies/rules/FIN-001", json={"enabled": False}).json()["enabled"] is False
    # With the duplicate-payment rule off, the same action is no longer stopped by that rule.
    r = client.post("/api/v1/verify", json=body_for("fin_bad_01")).json()
    assert all("already paid" not in reason for reason in r["reasons"])
    assert [x for x in client.get("/api/policies").json()["rules"] if x["id"] == "FIN-001"][0]["enabled"] is False
    assert client.put("/api/policies/rules/NOPE", json={"enabled": True}).status_code == 404
    assert client.put("/api/policies/thresholds", json={"approve": 0.9, "block": 0.6}).status_code == 200
    assert client.get("/api/policies").json()["thresholds"]["approve"] == 0.9
    assert client.put("/api/policies/thresholds", json={"approve": 0.4, "block": 0.6}).status_code == 422
    assert client.get("/api/audit/verify").json()["ok"] is True


class _Http:
    """Lets the SDK talk to the in-process app."""

    def __init__(self, client):
        self.client = client

    def post(self, url, **kw):
        return self.client.post(url.replace("http://test", ""), **kw)

    def get(self, url, **kw):
        return self.client.get(url.replace("http://test", ""), **kw)


def sdk(client) -> AgentVerify:
    av = AgentVerify("http://test", agent="sdk-test")
    av._http = _Http(client)
    return av


def test_sdk_check_and_guard(client):
    av = sdk(client)
    ok = av.check("pay_invoice", CASES["fin_good_01"].action.args, task=CASES["fin_good_01"].action.task, statement=CASES["fin_good_01"].action.answer)
    assert ok.allowed and ok.decision == "APPROVE"

    paid = []

    @av.guard("pay_invoice", task=CASES["fin_bad_01"].action.task)
    def pay(**kwargs):
        paid.append(kwargs)

    with pytest.raises(ActionBlocked):
        pay(**CASES["fin_bad_01"].action.args)
    assert paid == []


def test_sdk_guard_raises_approval_required_with_an_id(client):
    av = sdk(client)

    @av.guard("pay_invoice", task=CASES["fin_bad_03"].action.task)
    def pay(**kwargs):
        raise AssertionError("must not run")

    with pytest.raises(ApprovalRequired) as err:
        pay(**CASES["fin_bad_03"].action.args)
    assert err.value.decision.approval_id


@pytest.mark.anyio
async def test_mcp_server_exposes_guarded_tools_and_enforces_policy(client, monkeypatch):
    from mcp.shared.memory import create_connected_server_and_client_session

    from app import mcp_server

    monkeypatch.setattr(mcp_server, "_client", lambda: sdk(client))
    async with create_connected_server_and_client_session(mcp_server.mcp._mcp_server) as session:
        tools = {t.name for t in (await session.list_tools()).tools}
        assert {"verify_action", "pay_invoice", "grant_access", "export_data", "check_approval", "complete_approved_action"} <= tools
        a = CASES["fin_good_01"].action
        ok = await session.call_tool("pay_invoice", {**a.args, "rationale": a.answer})
        assert "Done. Paid $4,200.00" in ok.content[0].text
        bad = CASES["fin_bad_01"].action
        blocked = await session.call_tool("pay_invoice", {**bad.args, "rationale": bad.answer})
        assert blocked.content[0].text.startswith("Blocked.")
        big = CASES["fin_bad_03"].action
        pending = await session.call_tool("pay_invoice", {**big.args, "rationale": big.answer})
        assert "A person must approve this first" in pending.content[0].text


@pytest.fixture
def anyio_backend():
    return "asyncio"
