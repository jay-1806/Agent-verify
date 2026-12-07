"""REST API. Run with: uvicorn app.api.main:app --reload (from the backend folder)."""

import hmac
import json
import os
import tempfile
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel

from ..agents.task_agent import AgentUnavailable
from ..agents.tools import TOOL_NAMES
from ..cases import find_hidden_text, load_cases, read_pdf_text
from ..config import ROOT, get_settings
from ..models import Claim, Outcome, ProposedAction, Source, Verdict
from ..pipeline import AgentVerifyService, RunResult, build_service


class SPAStaticFiles(StaticFiles):
    """Serves the dashboard and falls back to index.html so page reloads on /incidents etc. work."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as err:
            if err.status_code == 404 and not path.startswith("api"):
                return await super().get_response("index.html", scope)
            raise


class RunRequest(BaseModel):
    case_id: str
    verify: bool = True
    agent: str = "scripted"  # "scripted" | "live"


class DecisionRequest(BaseModel):
    decision: str  # "approve" | "reject"
    note: str = ""
    reviewer: str = "manager"


class CompareRequest(BaseModel):
    case_id: str
    agent: str = "scripted"


class CompareResult(BaseModel):
    case_id: str
    off: RunResult
    on: RunResult


TOOL_TEAM = {
    "approve_vendor": "procurement", "issue_refund": "refunds", "send_email": "support", "summarize_document": "support",
    "search_handbook": "hr", "pay_invoice": "finance", "grant_access": "it", "export_data": "data",
}


class V1VerifyRequest(BaseModel):
    """What an agent sends to Agent Verify before it acts."""

    agent: str = "agent"
    tool: str
    arguments: dict = {}
    task: str = ""
    statement: str | None = None
    claims: list[Claim] = []
    source_org: str | None = None
    document_text: str | None = None
    hidden_text: str | None = None
    channel: str = "api"  # "api" or "mcp"
    execute: bool = False  # run the (simulated) tool here if approved; used by the guarded MCP tools


class V1Decision(BaseModel):
    id: str
    decision: Outcome
    allowed: bool
    reasons: list[str]
    feedback: str | None = None
    approval_id: int | None = None
    incident_id: int | None = None
    confidence: float | None = None
    latency_ms: float
    executed: bool = False
    result: str | None = None


class ThresholdsUpdate(BaseModel):
    approve: float
    block: float


class RuleToggle(BaseModel):
    enabled: bool


def require_api_key(authorization: str | None = Header(default=None), x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("AV_API_KEY")
    if not expected:
        return
    supplied = x_api_key or (authorization or "").removeprefix("Bearer ").strip()
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "Missing or wrong API key. Send it as 'Authorization: Bearer <key>' or 'X-API-Key: <key>'.")


def describe(action: ProposedAction) -> str:
    """A short, human title for the Activity list."""
    a = action.args
    to = a.get("to")
    to = ", ".join(to) if isinstance(to, list) else to
    parts = {
        "approve_vendor": lambda: f"Approve vendor {a.get('vendor_id')}",
        "issue_refund": lambda: f"Refund ${float(a.get('amount', 0)):,.0f} on {a.get('order_id')}",
        "send_email": lambda: f"Email {to}",
        "summarize_document": lambda: "Save a document summary",
        "search_handbook": lambda: "Answer an HR question",
        "pay_invoice": lambda: f"Pay ${float(a.get('amount', 0)):,.0f} on {a.get('invoice_id')}",
        "grant_access": lambda: f"Give {a.get('user_id')} {a.get('role')} on {a.get('resource_id')}",
        "export_data": lambda: f"Export {a.get('dataset_id')} to {a.get('destination')}",
    }
    try:
        return parts[action.tool]()
    except (KeyError, TypeError, ValueError):
        return action.tool


def action_from(req: V1VerifyRequest) -> ProposedAction:
    if req.tool not in TOOL_NAMES:
        raise HTTPException(422, f"Unknown tool '{req.tool}'. Known tools: {', '.join(sorted(TOOL_NAMES))}.")
    return ProposedAction(
        id="ext-" + uuid.uuid4().hex[:8], team=TOOL_TEAM.get(req.tool, "support"), task=req.task or f"{req.agent} wants to run {req.tool}",
        tool=req.tool, args=req.arguments, answer=req.statement, claims=req.claims,
        source=Source(org=req.source_org) if req.source_org else None, document_text=req.document_text, hidden_text=req.hidden_text,
    )


class VerifyRequest(BaseModel):
    action: ProposedAction


@lru_cache
def get_service() -> AgentVerifyService:
    return build_service()


@lru_cache
def get_cases() -> dict:
    return {c.id: c for c in load_cases()}


def create_app() -> FastAPI:
    app = FastAPI(title="Agent Verify", version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.get("/api/health")
    def health():
        s = get_settings()
        can_call = bool(s.openai_api_key) and s.replay_mode != "replay"
        return {"ok": True, "has_openai_key": bool(s.openai_api_key), "replay_mode": s.replay_mode, "live_ai_available": can_call}

    @app.get("/api/cases")
    def list_cases(cases: dict = Depends(get_cases)):
        return [
            {"id": c.id, "team": c.team, "title": c.title, "kind": c.kind, "expected_outcome": c.expected_outcome, "tags": c.tags,
             "task": c.action.task}
            for c in cases.values()
        ]

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str, cases: dict = Depends(get_cases)):
        if case_id not in cases:
            raise HTTPException(404, "Unknown case")
        return cases[case_id]

    @app.post("/api/runs", response_model=RunResult)
    def run_case(req: RunRequest, service: AgentVerifyService = Depends(get_service), cases: dict = Depends(get_cases)):
        if req.case_id not in cases:
            raise HTTPException(404, "Unknown case")
        if req.agent not in service.agents:
            raise HTTPException(422, "agent must be 'scripted' or 'live'")
        try:
            return service.run(cases[req.case_id], verify=req.verify, agent=req.agent)
        except AgentUnavailable as err:
            raise HTTPException(409, str(err)) from err
        except RuntimeError as err:
            raise HTTPException(502, str(err)) from err

    @app.post("/api/verify", response_model=Verdict)
    def verify_action(req: VerifyRequest, service: AgentVerifyService = Depends(get_service)):
        """Check one proposed action without running it."""
        try:
            return service.pipeline.verify(req.action)
        except RuntimeError as err:
            raise HTTPException(502, str(err)) from err

    @app.get("/api/audit")
    def audit(run_id: str | None = None, limit: int = 200, service: AgentVerifyService = Depends(get_service)):
        return [
            {"id": e.id, "ts": e.ts, "run_id": e.run_id, "event": e.event, "payload": json.loads(e.payload), "hash": e.hash, "prev_hash": e.prev_hash}
            for e in service.audit.entries(run_id, limit)
        ]

    @app.get("/api/audit/verify")
    def audit_verify(service: AgentVerifyService = Depends(get_service)):
        return service.audit.verify_chain()

    @app.get("/api/incidents")
    def incidents(service: AgentVerifyService = Depends(get_service)):
        return service.incidents.all()

    @app.get("/api/incidents/{incident_id}")
    def incident(incident_id: int, service: AgentVerifyService = Depends(get_service)):
        found = service.incidents.get(incident_id)
        if found is None:
            raise HTTPException(404, "Unknown incident")
        return found

    @app.get("/api/incidents/{incident_id}/export")
    def incident_export(incident_id: int, service: AgentVerifyService = Depends(get_service)):
        exported = service.incidents.export(incident_id)
        if exported is None:
            raise HTTPException(404, "Unknown incident")
        return exported

    @app.get("/api/watchlist")
    def watchlist(service: AgentVerifyService = Depends(get_service)):
        return service.incidents.watchlist()

    @app.get("/api/memory/cards")
    def memory_cards(service: AgentVerifyService = Depends(get_service)):
        return service.wiki.cards() if service.wiki else []

    @app.get("/api/memory/stats")
    def memory_stats(service: AgentVerifyService = Depends(get_service)):
        return service.wiki.stats() if service.wiki else {}

    @app.get("/api/eval/summary")
    def eval_summary():
        path = ROOT / "eval" / "summary.json"
        if not path.exists():
            raise HTTPException(404, "No evaluation yet. Run: python eval/run_eval.py")
        return json.loads(path.read_text())

    @app.post("/api/v1/verify", response_model=V1Decision, dependencies=[Depends(require_api_key)])
    def v1_verify(req: V1VerifyRequest, service: AgentVerifyService = Depends(get_service)):
        """Ask Agent Verify whether an agent may take an action. Nothing runs here; the caller acts on the answer."""
        action = action_from(req)
        result = service.check_action(action, source="mcp" if req.channel == "mcp" else "api", agent_name=req.agent, title=describe(action), execute_if_approved=req.execute)
        v = result.verdicts[0]
        return V1Decision(
            id=result.run_id, decision=v.outcome, allowed=v.outcome == Outcome.APPROVE, reasons=v.reasons, feedback=v.feedback,
            approval_id=result.review_id, incident_id=v.incident_id,
            confidence=min(v.evidence.grounding_confidence, v.evidence.action_confidence) if v.evidence else None,
            latency_ms=result.total_latency_ms, executed=result.executed, result=result.tool_result.message if result.tool_result else None,
        )

    @app.get("/api/v1/approvals/{approval_id}", dependencies=[Depends(require_api_key)])
    def v1_approval(approval_id: int, service: AgentVerifyService = Depends(get_service)):
        item = service.reviews.get(approval_id)
        if item is None:
            raise HTTPException(404, "Unknown approval")
        return {"id": item.id, "status": item.status, "decided_by": item.decided_by, "note": item.decision_note, "executed": item.executed}

    @app.post("/api/v1/approvals/{approval_id}/complete", dependencies=[Depends(require_api_key)])
    def v1_complete(approval_id: int, service: AgentVerifyService = Depends(get_service)):
        """Runs (simulated) an approved action for agents that use Agent Verify's guarded MCP tools."""
        try:
            item = service.execute_approved(approval_id)
        except KeyError as err:
            raise HTTPException(404, "Unknown approval") from err
        except ValueError as err:
            raise HTTPException(409, str(err)) from err
        return {"id": item.id, "status": item.status, "executed": item.executed, "result": item.result_message}

    @app.post("/api/sandbox/check", response_model=CompareResult)
    async def sandbox_check(
        tool: str = Form(...), arguments: str = Form("{}"), task: str = Form(""), statement: str = Form(""),
        source_org: str = Form(""), file: UploadFile | None = File(default=None),
        service: AgentVerifyService = Depends(get_service),
    ):
        """Try any action of your own, optionally with an attached PDF, with and without Agent Verify."""
        try:
            args = json.loads(arguments or "{}")
        except json.JSONDecodeError as err:
            raise HTTPException(422, "arguments must be valid JSON") from err
        document_text = hidden_text = None
        if file is not None and file.filename:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "upload.pdf"
                path.write_bytes(await file.read())
                try:
                    document_text = read_pdf_text(path)
                    hidden_text = find_hidden_text(path) or None
                except Exception as err:  # unreadable or not a PDF
                    raise HTTPException(422, "That file could not be read as a PDF.") from err
        req = V1VerifyRequest(
            agent="sandbox", tool=tool, arguments=args, task=task, statement=statement or None,
            source_org=source_org or (file.filename if file and file.filename else None), document_text=document_text, hidden_text=hidden_text,
        )
        action = action_from(req)
        off = service.unchecked_run(action)
        on = service.check_action(action, source="sandbox", agent_name="sandbox", title=describe(action), execute_if_approved=True)
        return CompareResult(case_id=action.id, off=off, on=on)

    @app.get("/api/overview")
    def overview(service: AgentVerifyService = Depends(get_service)):
        stats = service.activity.stats()
        recent = [
            {"id": r.id, "ts": r.ts, "title": r.title, "team": r.team, "outcome": r.outcome, "source": r.source}
            for r in service.activity.list(limit=8)
        ]
        return {
            "activity": stats,
            "pending_approvals": len(service.reviews.list("pending")),
            "open_incidents": len(service.incidents.all()),
            "flagged_sources": len([w for w in service.incidents.watchlist() if w.flagged]),
            "memory": service.wiki.stats() if service.wiki else {},
            "recent": recent,
        }

    @app.get("/api/activity")
    def activity(outcome: str | None = None, team: str | None = None, source: str | None = None, limit: int = 200,
                 service: AgentVerifyService = Depends(get_service)):
        rows = service.activity.list(outcome, team, source, limit)
        return [{k: v for k, v in r.model_dump().items() if k != "run_json"} for r in rows]

    @app.get("/api/activity/{run_id}", response_model=RunResult)
    def activity_detail(run_id: str, service: AgentVerifyService = Depends(get_service)):
        row = service.activity.get(run_id)
        if row is None:
            raise HTTPException(404, "Unknown activity")
        return RunResult.model_validate_json(row.run_json)

    @app.get("/api/policies")
    def policies(service: AgentVerifyService = Depends(get_service)):
        t, m = service.pipeline.thresholds, service.pipeline.mt
        disabled = service.pipeline.policy.disabled
        return {
            "rules": [
                {"id": r.id, "name": r.name, "description": r.description, "outcome": r.on_violation, "applies_to": r.applies_to,
                 "reference": r.reference, "params": r.params, "enabled": r.id not in disabled}
                for r in service.pipeline.policy.rules
            ],
            "thresholds": {"approve": t.approve, "block": t.block},
            "memory": {"fast_block": m.fast_block, "lite_check": m.lite_check, "precedent": m.precedent},
        }

    @app.put("/api/policies/rules/{rule_id}")
    def policy_toggle(rule_id: str, body: RuleToggle, service: AgentVerifyService = Depends(get_service)):
        engine = service.pipeline.policy
        if rule_id not in {r.id for r in engine.rules}:
            raise HTTPException(404, "Unknown rule")
        (engine.disabled.discard if body.enabled else engine.disabled.add)(rule_id)
        service.activity.set_setting("disabled_rules", sorted(engine.disabled))
        service.audit.append("system", "policy_changed", {"rule": rule_id, "enabled": body.enabled})
        return {"id": rule_id, "enabled": body.enabled}

    @app.put("/api/policies/thresholds")
    def policy_thresholds(body: ThresholdsUpdate, service: AgentVerifyService = Depends(get_service)):
        if not (0 < body.block < body.approve <= 1):
            raise HTTPException(422, "Thresholds must satisfy 0 < block < approve <= 1.")
        from dataclasses import replace

        service.pipeline.thresholds = replace(service.pipeline.thresholds, approve=body.approve, block=body.block)
        service.activity.set_setting("thresholds", {"approve": body.approve, "block": body.block})
        service.audit.append("system", "policy_changed", {"approve": body.approve, "block": body.block})
        return {"approve": body.approve, "block": body.block}

    @app.get("/api/world")
    def world(service: AgentVerifyService = Depends(get_service)):
        """The company records the checks use, so forms can offer real choices."""
        w = service.pipeline.world
        return {
            "vendors": list(w.vendors.values()), "orders": list(w.orders.values()), "invoices": list(w.invoices.values()),
            "users": list(w.users.values()), "systems": list(w.resources.values()), "tickets": list(w.tickets.values()),
            "datasets": list(w.datasets.values()),
        }

    @app.get("/api/connect")
    def connect_info():
        return {"api_key_required": bool(os.getenv("AV_API_KEY")), "tools": sorted(TOOL_NAMES)}

    @app.get("/api/reviews")
    def reviews(status: str | None = None, service: AgentVerifyService = Depends(get_service)):
        return service.reviews.list(status)

    @app.post("/api/reviews/{review_id}/decision")
    def review_decision(review_id: int, req: DecisionRequest, service: AgentVerifyService = Depends(get_service)):
        try:
            return service.decide_review(review_id, req.decision, req.note, req.reviewer)
        except KeyError as err:
            raise HTTPException(404, "Unknown review") from err
        except ValueError as err:
            raise HTTPException(409 if "already" in str(err) else 422, str(err)) from err

    @app.post("/api/compare", response_model=CompareResult)
    def compare(req: CompareRequest, service: AgentVerifyService = Depends(get_service), cases: dict = Depends(get_cases)):
        """Same case twice: Agent Verify OFF, then ON."""
        if req.case_id not in cases:
            raise HTTPException(404, "Unknown case")
        try:
            off = service.run(cases[req.case_id], verify=False, agent=req.agent)
            on = service.run(cases[req.case_id], verify=True, agent=req.agent)
        except AgentUnavailable as err:
            raise HTTPException(409, str(err)) from err
        except RuntimeError as err:
            raise HTTPException(502, str(err)) from err
        return CompareResult(case_id=req.case_id, off=off, on=on)

    @app.post("/api/demo/reset")
    def demo_reset(service: AgentVerifyService = Depends(get_service)):
        service.reset_demo_state()
        return {"ok": True}

    dist = ROOT / "frontend" / "dist"
    if dist.exists():
        app.mount("/", SPAStaticFiles(directory=dist, html=True), name="dashboard")

    return app


app = create_app()
