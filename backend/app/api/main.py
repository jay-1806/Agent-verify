"""REST API. Run with: uvicorn app.api.main:app --reload (from the backend folder)."""

import json
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel

from ..agents.task_agent import AgentUnavailable
from ..cases import load_cases
from ..config import ROOT, get_settings
from ..models import ProposedAction, Verdict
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
             "task": c.action.task, "featured": "featured" in c.tags}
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
