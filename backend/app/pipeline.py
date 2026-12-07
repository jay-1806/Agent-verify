"""Layer 2: the Agent Verify pipeline and the run service that wraps agent + verifier + tools."""

import time
import uuid

from pydantic import BaseModel, Field

from .agents.task_agent import LiveAgent, ScriptedAgent, TaskAgent
from .agents.tools import ToolResult, execute
from .audit.log import AuditLog, make_engine
from .config import Settings, get_settings
from .data_store import WorldData
from .models import Case, Outcome, ProposedAction, Verdict
from .policies.engine import PolicyEngine
from .replay import ReplayStore
from .router.router import Thresholds, merge_threat, route
from .verifier.backends import OpenAIDecisionsBackend, VerifierBackend
from .verifier.decisions import DecisionsClient
from .verifier.injection import scan_action


class RunResult(BaseModel):
    run_id: str
    case_id: str
    verify: bool
    agent: str
    proposals: list[ProposedAction] = Field(default_factory=list)
    verdicts: list[Verdict] = Field(default_factory=list)
    final_outcome: Outcome | None = None  # None when verification was off
    executed: bool = False
    tool_result: ToolResult | None = None
    total_latency_ms: float = 0.0
    total_cost_usd: float = 0.0

    @property
    def first_outcome(self) -> Outcome | None:
        """The verdict on the agent's first proposal (before any recheck)."""
        return self.verdicts[0].outcome if self.verdicts else None


class VerifyPipeline:
    def __init__(self, policy: PolicyEngine, backend: VerifierBackend | None, thresholds: Thresholds | None = None):
        self.policy = policy
        self.backend = backend
        self.thresholds = thresholds or Thresholds()

    def verify(self, action: ProposedAction, recheck_count: int = 0, stricter: bool = False) -> Verdict:
        started = time.perf_counter()
        policy = self.policy.evaluate(action)
        threat = scan_action(action)
        evidence = self.backend.check(action) if self.backend else None
        threat = merge_threat(threat, evidence, self.thresholds)
        decision = route(policy, threat, evidence, recheck_count, self.thresholds, stricter)
        return Verdict(
            id=uuid.uuid4().hex[:12],
            action_id=action.id,
            outcome=decision.outcome,
            reasons=decision.reasons,
            policy=policy,
            threat=threat,
            evidence=evidence,
            recheck_count=recheck_count,
            feedback=decision.feedback,
            latency_ms=(time.perf_counter() - started) * 1000,
            cost_usd=evidence.cost_usd if evidence else 0.0,
        )


class AgentVerifyService:
    def __init__(self, pipeline: VerifyPipeline, audit: AuditLog, agents: dict[str, TaskAgent]):
        self.pipeline = pipeline
        self.audit = audit
        self.agents = agents

    def run(self, case: Case, verify: bool = True, agent: str = "scripted") -> RunResult:
        started = time.perf_counter()
        run_id = uuid.uuid4().hex[:12]
        task_agent = self.agents[agent]
        result = RunResult(run_id=run_id, case_id=case.id, verify=verify, agent=agent)

        action = task_agent.propose(case)
        result.proposals.append(action)
        self.audit.append(run_id, "proposed", {"case": case.id, "verify": verify, "action": action.model_dump(exclude={"document_text"})})

        if not verify:
            result.tool_result = execute(action)
            result.executed = True
            self.audit.append(run_id, "executed_unchecked", {"tool": action.tool, "result": result.tool_result.message})
        else:
            recheck_count = 0
            while True:
                verdict = self.pipeline.verify(action, recheck_count)
                result.verdicts.append(verdict)
                result.total_cost_usd += verdict.cost_usd
                self.audit.append(run_id, "verdict", {"outcome": verdict.outcome, "reasons": verdict.reasons, "threat": verdict.threat.model_dump(), "confidence": verdict.evidence.action_confidence if verdict.evidence else None})
                if verdict.outcome != Outcome.RECHECK:
                    break
                recheck_count += 1
                action = task_agent.revise(case, action, verdict.feedback or "")
                result.proposals.append(action)
                self.audit.append(run_id, "rechecked", {"feedback": verdict.feedback, "new_action": action.model_dump(exclude={"document_text"})})
            result.final_outcome = verdict.outcome
            if verdict.outcome == Outcome.APPROVE:
                result.tool_result = execute(action)
                result.executed = True
                self.audit.append(run_id, "executed", {"tool": action.tool, "result": result.tool_result.message})
            else:
                self.audit.append(run_id, "withheld", {"outcome": verdict.outcome})

        result.total_latency_ms = (time.perf_counter() - started) * 1000
        return result


def build_service(settings: Settings | None = None, replay_mode: str | None = None) -> AgentVerifyService:
    settings = settings or get_settings()
    mode = replay_mode or settings.replay_mode
    can_call = bool(settings.openai_api_key)
    world = WorldData.load(settings)
    decisions = DecisionsClient(
        settings.openai_api_key,
        ReplayStore(settings.data_dir / "replay" / "decisions.json", mode, can_call),
        settings.decisions_model,
    )
    backend = OpenAIDecisionsBackend(decisions, world, settings.as_of.isoformat())
    pipeline = VerifyPipeline(PolicyEngine(world=world, as_of=settings.as_of), backend)
    agents: dict[str, TaskAgent] = {
        "scripted": ScriptedAgent(),
        "live": LiveAgent(
            settings.openai_api_key, ReplayStore(settings.data_dir / "replay" / "agent.json", mode, can_call), world, settings.agent_model
        ),
    }
    return AgentVerifyService(pipeline, AuditLog(make_engine(settings.db_url)), agents)
