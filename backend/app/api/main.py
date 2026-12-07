"""REST API. Run with: uvicorn app.api.main:app --reload (from the backend folder)."""

import json
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ..cases import load_cases
from ..config import get_settings
from ..models import ProposedAction, Verdict
from ..pipeline import AgentVerifyService, RunResult, build_service


class RunRequest(BaseModel):
    case_id: str
    verify: bool = True
    agent: str = "scripted"  # "scripted" | "live"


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
        return {"ok": True, "has_openai_key": bool(s.openai_api_key), "replay_mode": s.replay_mode}

    @app.get("/api/cases")
    def list_cases(cases: dict = Depends(get_cases)):
        return [
            {"id": c.id, "team": c.team, "title": c.title, "kind": c.kind, "expected_outcome": c.expected_outcome, "tags": c.tags, "task": c.action.task}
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

    return app


app = create_app()
