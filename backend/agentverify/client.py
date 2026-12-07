"""Small HTTP client for the Agent Verify API."""

import functools
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import httpx


@dataclass
class Decision:
    id: str
    decision: str  # APPROVE | RECHECK | ESCALATE | BLOCK | BLOCK_AND_REPORT
    allowed: bool
    reasons: list[str] = field(default_factory=list)
    feedback: str | None = None
    approval_id: int | None = None
    incident_id: int | None = None
    confidence: float | None = None
    executed: bool = False
    result: str | None = None

    @property
    def needs_approval(self) -> bool:
        return self.decision == "ESCALATE"


class ActionBlocked(Exception):
    def __init__(self, decision: Decision):
        super().__init__(f"{decision.decision}: {' '.join(decision.reasons[:2])}")
        self.decision = decision


class ApprovalRequired(ActionBlocked):
    """A person has to decide. Use `decision.approval_id` with `AgentVerify.wait_for_approval`."""


class AgentVerify:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, agent: str = "agent", timeout: float = 60.0):
        self.base_url = (base_url or os.getenv("AV_URL") or "http://localhost:8000").rstrip("/")
        self.api_key = api_key or os.getenv("AV_API_KEY")
        self.agent = agent
        self._http = httpx.Client(timeout=timeout)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def check(self, tool: str, arguments: dict[str, Any], *, task: str = "", statement: str | None = None, source_org: str | None = None,
              document_text: str | None = None, hidden_text: str | None = None, channel: str = "api", execute: bool = False) -> Decision:
        body = {
            "agent": self.agent, "tool": tool, "arguments": arguments, "task": task, "statement": statement, "source_org": source_org,
            "document_text": document_text, "hidden_text": hidden_text, "channel": channel, "execute": execute,
        }
        res = self._http.post(f"{self.base_url}/api/v1/verify", json=body, headers=self._headers())
        if res.status_code >= 400:
            try:
                detail = res.json().get("detail", res.text)
            except ValueError:
                detail = res.text
            raise RuntimeError(f"Agent Verify said {res.status_code}: {detail}")
        d = res.json()
        return Decision(
            id=d["id"], decision=d["decision"], allowed=d["allowed"], reasons=d["reasons"], feedback=d.get("feedback"),
            approval_id=d.get("approval_id"), incident_id=d.get("incident_id"), confidence=d.get("confidence"),
            executed=d.get("executed", False), result=d.get("result"),
        )

    def approval(self, approval_id: int) -> dict[str, Any]:
        res = self._http.get(f"{self.base_url}/api/v1/approvals/{approval_id}", headers=self._headers())
        res.raise_for_status()
        return res.json()

    def complete(self, approval_id: int) -> dict[str, Any]:
        res = self._http.post(f"{self.base_url}/api/v1/approvals/{approval_id}/complete", headers=self._headers())
        if res.status_code >= 400:
            raise RuntimeError(res.json().get("detail", res.text))
        return res.json()

    def wait_for_approval(self, approval_id: int, timeout: float = 300.0, poll: float = 2.0) -> bool:
        """Blocks until a person decides. Returns True if approved, False if rejected, raises TimeoutError otherwise."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.approval(approval_id)["status"]
            if status != "pending":
                return status == "approved"
            time.sleep(poll)
        raise TimeoutError(f"No decision on approval {approval_id} within {timeout:.0f} seconds.")

    def guard(self, tool: str, *, task: str = "", wait_for_approval: bool = False) -> Callable:
        """Decorator: the function only runs if Agent Verify allows it. Keyword arguments are what gets checked."""

        def wrap(fn: Callable) -> Callable:
            @functools.wraps(fn)
            def inner(**kwargs: Any):
                decision = self.check(tool, kwargs, task=task or fn.__name__)
                if decision.allowed:
                    return fn(**kwargs)
                if decision.needs_approval and wait_for_approval and decision.approval_id is not None and self.wait_for_approval(decision.approval_id):
                    return fn(**kwargs)
                raise (ApprovalRequired if decision.needs_approval else ActionBlocked)(decision)

            return inner

        return wrap
