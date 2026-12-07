"""Layer 2: the Agent Verify pipeline and the run service that wraps agent + verifier + tools."""

import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import date

import httpx
from pydantic import BaseModel, Field

from .agents.task_agent import AgentUnavailable, LiveAgent, ScriptedAgent, TaskAgent
from .agents.tools import ToolResult, execute
from .activity.store import ActivityStore
from .audit.log import AuditLog, make_engine
from .config import Settings, get_settings
from .data_store import WorldData
from .incidents.store import IncidentStore
from .memory.embeddings import Embedder
from .memory.summary import key_facts, summarize
from .memory.wiki import Match, VerificationWiki
from .models import Case, MemoryInfo, Outcome, Precedent, ProposedAction, ThreatReport, Verdict
from .policies.engine import PolicyEngine
from .replay import ReplayMiss, ReplayStore
from .review.store import ReviewItem, ReviewStore
from .router.router import Thresholds, merge_threat, route
from .verifier.backends import OpenAIDecisionsBackend, VerifierBackend
from .verifier.decisions import DecisionsClient
from .verifier.injection import OUTBOUND_TOOLS, scan_action


log = logging.getLogger("agent_verify")

# Things that can stop an outside check from answering. None of them may crash a run.
CHECK_UNAVAILABLE = (ReplayMiss, RuntimeError, httpx.HTTPError)


@dataclass(frozen=True)
class MemoryThresholds:
    fast_block: float = 0.92  # known attack seen again: block without a model call
    lite_check: float = 0.92  # known-good pattern: run the smaller, cheaper check
    precedent: float = 0.85  # a human decided a similar case: show it to the reviewer
    duplicate: float = 0.99  # near-identical to a stored card: do not store another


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
    review_id: int | None = None  # set when the action is waiting for a human

    @property
    def first_outcome(self) -> Outcome | None:
        """The verdict on the agent's first proposal (before any recheck)."""
        return self.verdicts[0].outcome if self.verdicts else None


def _attack_type_from(card) -> str:
    import json

    for fact in json.loads(card.facts or "[]"):
        if fact.startswith("attack: "):
            return fact.split(": ", 1)[1]
    return "prompt_injection"


def _why_unavailable(err: Exception) -> str:
    if isinstance(err, ReplayMiss):
        return "The AI evidence check has no saved answer for this request and no OpenAI key is set, so it could not run."
    if isinstance(err, httpx.HTTPError):
        return "The AI evidence check could not reach OpenAI, so it could not run."
    return "The AI evidence check is not available, so it could not run."


class VerifyPipeline:
    def __init__(
        self,
        policy: PolicyEngine,
        backend: VerifierBackend | None,
        thresholds: Thresholds | None = None,
        wiki: VerificationWiki | None = None,
        world: WorldData | None = None,
        as_of: date | None = None,
        memory_thresholds: MemoryThresholds | None = None,
    ):
        self.policy = policy
        self.backend = backend
        self.thresholds = thresholds or Thresholds()
        self.wiki = wiki
        self.world = world
        self.as_of = as_of or date.today()
        self.mt = memory_thresholds or MemoryThresholds()

    def _precedent(self, matches: list[Match]) -> Precedent | None:
        for m in matches:
            if m.card.decided_by == "human" and m.similarity >= self.mt.precedent:
                return Precedent(
                    card_id=m.card.id, summary=m.card.summary, verdict=m.card.verdict, decided_by="human",
                    decided_at=m.card.created_at, similarity=round(m.similarity, 3), reason=m.card.reason,
                )
        return None

    def verify(self, action: ProposedAction, recheck_count: int = 0, stricter: bool = False, run_id: str = "adhoc") -> Verdict:
        started = time.perf_counter()
        matches: list[Match] = []
        summary = None
        use_memory = bool(self.wiki and self.world and recheck_count == 0)
        if use_memory:
            summary = summarize(action, self.world, self.as_of)
            try:
                matches = self.wiki.lookup(summary, team=action.team)
            except CHECK_UNAVAILABLE as err:
                log.warning("Memory search unavailable, continuing without it: %s", err)
        best = matches[0] if matches else None

        policy = self.policy.evaluate(action)
        threat = scan_action(action)
        memory = MemoryInfo(mode="miss", summary=summary) if use_memory else None
        evidence = None
        unavailable: str | None = None

        if best and best.card.verdict == Outcome.BLOCK_AND_REPORT and best.similarity >= self.mt.fast_block:
            signal = f"matches a known attack ({best.similarity:.0%} similar)"
            if threat.detected:
                threat = threat.model_copy(update={"signals": threat.signals + [signal]})
            else:
                threat = ThreatReport(
                    detected=True, attack_type=_attack_type_from(best.card), severity="high",
                    excerpt=(action.hidden_text or "")[:200] or None, signals=[signal],
                )
            card = best.card
            memory = MemoryInfo(
                mode="fast_block", card_id=card.id, similarity=round(best.similarity, 3), summary=card.summary,
                incident_id=card.incident_id, saved_tokens=card.evidence_tokens, saved_ms=card.evidence_ms,
                saved_usd=card.evidence_usd,
            )
        elif self.backend:
            lite = bool(
                best and best.card.verdict == Outcome.APPROVE and best.similarity >= self.mt.lite_check
                and not policy.violations and not threat.detected
            )
            try:
                evidence = self.backend.check(action, lite=lite)
            except CHECK_UNAVAILABLE as err:
                log.warning("Evidence check unavailable: %s", err)
                unavailable = _why_unavailable(err)
                lite = False
            if lite and evidence is not None:
                merged = merge_threat(threat, evidence, self.thresholds)
                if route(policy, merged, evidence, recheck_count, self.thresholds, stricter).outcome == Outcome.APPROVE:
                    card = best.card
                    memory = MemoryInfo(
                        mode="lite_check", card_id=card.id, similarity=round(best.similarity, 3), summary=card.summary,
                        saved_tokens=max(0, card.evidence_tokens - evidence.input_tokens),
                        saved_ms=max(0.0, card.evidence_ms - evidence.latency_ms),
                        saved_usd=max(0.0, card.evidence_usd - evidence.cost_usd),
                    )
                else:
                    cheap = evidence
                    try:
                        evidence = self.backend.check(action, lite=False)
                        evidence = evidence.model_copy(update={"cost_usd": evidence.cost_usd + cheap.cost_usd})
                    except CHECK_UNAVAILABLE as err:
                        log.warning("Evidence check unavailable: %s", err)
                        evidence, unavailable = None, _why_unavailable(err)

        threat = merge_threat(threat, evidence, self.thresholds)
        decision = route(policy, threat, evidence, recheck_count, self.thresholds, stricter)
        if unavailable and evidence is None:
            decision.reasons.append(unavailable)
        precedent = self._precedent(matches)
        if precedent and memory and memory.mode == "miss":
            memory = memory.model_copy(update={
                "mode": "precedent_only", "card_id": precedent.card_id, "similarity": precedent.similarity,
                "summary": precedent.summary,
            })

        if self.wiki and memory is not None:
            self.wiki.record(run_id, memory.mode, memory.card_id, memory.saved_tokens, memory.saved_ms, memory.saved_usd)

        # Saved API responses answer instantly, so add back the time the original calls took.
        replayed_ms = (evidence.latency_ms if evidence and evidence.replayed else 0.0) + (self.wiki.last_lookup_ms if use_memory else 0.0)
        return Verdict(
            id=uuid.uuid4().hex[:12], action_id=action.id, outcome=decision.outcome, reasons=decision.reasons,
            policy=policy, threat=threat, evidence=evidence, recheck_count=recheck_count, feedback=decision.feedback,
            memory=memory, precedent=precedent, latency_ms=(time.perf_counter() - started) * 1000 + replayed_ms,
            cost_usd=evidence.cost_usd if evidence else 0.0,
        )


class AgentVerifyService:
    def __init__(self, pipeline: VerifyPipeline, audit: AuditLog, agents: dict[str, TaskAgent], incidents: IncidentStore | None = None,
                 reviews: ReviewStore | None = None, activity: ActivityStore | None = None):
        self.reviews = reviews
        self.activity = activity
        self.pipeline = pipeline
        self.audit = audit
        self.agents = agents
        self.incidents = incidents
        self.wiki = pipeline.wiki

    def _apply_watchlist(self, verdict: Verdict, action: ProposedAction, flagged: bool) -> None:
        if not flagged or not action.source:
            return
        if action.tool in OUTBOUND_TOOLS and verdict.outcome == Outcome.APPROVE:
            verdict.outcome = Outcome.ESCALATE
            verdict.watchlist_note = f"{action.source.org} is on the watchlist, so outbound actions need human review."
            verdict.reasons.append(verdict.watchlist_note)
        else:
            verdict.watchlist_note = f"{action.source.org} is on the watchlist, so stricter thresholds were used."

    def _report_incident(self, run_id: str, case_id: str, action: ProposedAction, verdict: Verdict) -> None:
        if not self.incidents:
            return
        memory = verdict.memory
        from_memory = bool(memory and memory.mode == "fast_block")
        pattern_signals = [s for s in verdict.threat.signals if "model" not in s and "known attack" not in s]
        detected_by = "memory" if from_memory else "rules" if pattern_signals else "model"
        incident = self.incidents.report(
            run_id, case_id, action, verdict.threat, detected_by=detected_by,
            related_incident_id=memory.incident_id if from_memory else None,
        )
        verdict.incident_id = incident.id
        self.audit.append(run_id, "incident", {"incident_id": incident.id, "fault": incident.fault, "source": incident.source_org, "detected_by": detected_by})

    def _remember(self, action: ProposedAction, verdict: Verdict) -> None:
        wiki, world = self.wiki, self.pipeline.world
        if not wiki or not world or verdict.outcome not in (Outcome.APPROVE, Outcome.BLOCK, Outcome.BLOCK_AND_REPORT):
            return
        memory = verdict.memory
        if memory and (memory.mode in ("fast_block", "lite_check") or (memory.similarity or 0) >= self.pipeline.mt.duplicate):
            return
        summary = memory.summary if memory and memory.mode == "miss" and memory.summary else summarize(action, world, self.pipeline.as_of)
        facts = key_facts(action)
        if verdict.threat.detected:
            facts.append(f"attack: {verdict.threat.attack_type}")
        ev = verdict.evidence
        try:
            self._write_card(action, verdict, summary, facts, ev)
        except CHECK_UNAVAILABLE as err:
            log.warning("Could not save the case card: %s", err)

    def _write_card(self, action, verdict, summary, facts, ev) -> None:
        wiki = self.wiki
        wiki.write(
            team=action.team, tool=action.tool, summary=summary, facts=facts, verdict=verdict.outcome.value,
            reason=verdict.reasons[0] if verdict.reasons else "", rules_hit=[r.rule_id for r in verdict.policy.violations],
            confidence=ev.action_confidence if ev else 1.0, source_org=action.source.org if action.source else None,
            incident_id=verdict.incident_id, evidence_tokens=ev.input_tokens if ev else 0,
            evidence_ms=ev.latency_ms if ev else 0.0, evidence_usd=ev.cost_usd if ev else 0.0,
        )

    def _open_review(self, run_id: str, case_id: str, title: str, action: ProposedAction, verdict: Verdict, source: str = "sandbox") -> ReviewItem:
        precedent = verdict.precedent
        recommendation = None
        if precedent:
            recommendation = "approve" if precedent.verdict == Outcome.APPROVE else "reject"
        summary = verdict.memory.summary if verdict.memory and verdict.memory.summary else title
        item = self.reviews.create(
            run_id=run_id, case_id=case_id, team=action.team, title=summary, source=source,
            action_json=action.model_dump_json(exclude={"document_text"}),
            reasons_json=json.dumps(verdict.reasons),
            precedent_json=precedent.model_dump_json() if precedent else None,
            recommendation=recommendation,
        )
        self.audit.append(run_id, "review_opened", {"review_id": item.id, "recommendation": recommendation})
        return item

    def decide_review(self, review_id: int, decision: str, note: str = "", reviewer: str = "manager") -> ReviewItem:
        """A person approves or rejects an escalated action. Approved actions run; the decision is remembered."""
        item = self.reviews.get(review_id)
        if item is None:
            raise KeyError(review_id)
        if item.status != "pending":
            raise ValueError("This review was already decided.")
        if decision not in ("approve", "reject"):
            raise ValueError("decision must be 'approve' or 'reject'")
        action = ProposedAction.model_validate_json(item.action_json)
        approved = decision == "approve"
        executed = False
        if approved and item.source == "sandbox":
            result_message = "Executed after human approval: " + execute(action).message
            executed = True
        elif approved:
            result_message = "Approved. The agent that asked can now go ahead."
        else:
            result_message = "Rejected by a human. Nothing was executed."
        updated = self.reviews.decide(review_id, "approved" if approved else "rejected", reviewer, note, result_message)
        if executed:
            updated = self.reviews.mark_executed(review_id, result_message)
        self.audit.append(item.run_id, "human_decision", {"review_id": review_id, "decision": decision, "by": reviewer, "note": note, "result": result_message})
        if self.wiki and self.pipeline.world:
            try:
                self.wiki.write(
                    team=action.team, tool=action.tool, summary=item.title, facts=key_facts(action),
                    verdict=Outcome.APPROVE.value if approved else Outcome.BLOCK.value,
                    reason=note or ("Approved by a human reviewer." if approved else "Rejected by a human reviewer."),
                    rules_hit=[], confidence=1.0, decided_by="human", source_org=action.source.org if action.source else None,
                )
            except CHECK_UNAVAILABLE as err:
                log.warning("Could not save the human decision to memory: %s", err)
        return updated

    def execute_approved(self, review_id: int) -> ReviewItem:
        """Runs (simulated) an action a person approved, for agents that asked through the MCP server."""
        item = self.reviews.get(review_id)
        if item is None:
            raise KeyError(review_id)
        if item.status != "approved":
            raise ValueError(f"This request is {item.status}, so it cannot run.")
        if item.executed:
            raise ValueError("This approved action has already run.")
        action = ProposedAction.model_validate_json(item.action_json)
        message = "Executed after human approval: " + execute(action).message
        self.audit.append(item.run_id, "executed", {"tool": action.tool, "result": message, "review_id": review_id})
        return self.reviews.mark_executed(review_id, message)

    def check_action(self, action: ProposedAction, source: str = "api", agent_name: str = "agent", title: str | None = None,
                     execute_if_approved: bool = False) -> RunResult:
        """Checks an action an outside agent wants to take. Nothing runs here; the caller decides what to do with the answer."""
        started = time.perf_counter()
        run_id = uuid.uuid4().hex[:12]
        result = RunResult(run_id=run_id, case_id=action.id, verify=True, agent=agent_name)
        result.proposals.append(action)
        self.audit.append(run_id, "proposed", {"source": source, "agent": agent_name, "action": action.model_dump(exclude={"document_text"})})
        org = action.source.org if action.source else None
        flagged = bool(self.incidents and self.incidents.is_flagged(org))
        verdict = self.pipeline.verify(action, 0, stricter=flagged, run_id=run_id)
        self._apply_watchlist(verdict, action, flagged)
        if verdict.outcome == Outcome.BLOCK_AND_REPORT:
            self._report_incident(run_id, action.id, action, verdict)
        result.verdicts.append(verdict)
        result.total_cost_usd = verdict.cost_usd
        result.final_outcome = verdict.outcome
        self.audit.append(run_id, "verdict", {
            "outcome": verdict.outcome, "reasons": verdict.reasons, "threat": verdict.threat.model_dump(),
            "confidence": verdict.evidence.action_confidence if verdict.evidence else None,
            "memory": verdict.memory.model_dump() if verdict.memory else None,
        })
        self._remember(action, verdict)
        if verdict.outcome == Outcome.ESCALATE and self.reviews:
            result.review_id = self._open_review(run_id, action.id, title or action.task, action, verdict, source).id
        elif verdict.outcome != Outcome.APPROVE:
            self.audit.append(run_id, "withheld", {"outcome": verdict.outcome})
        if execute_if_approved and verdict.outcome == Outcome.APPROVE:
            result.tool_result = execute(action)
            result.executed = True
            self.audit.append(run_id, "executed", {"tool": action.tool, "result": result.tool_result.message})
        result.total_latency_ms = (time.perf_counter() - started) * 1000
        self._log_activity(result, source, agent_name, title or action.task)
        return result

    def _log_activity(self, result: RunResult, source: str, agent_name: str, title: str) -> None:
        if not self.activity or not result.verdicts:
            return
        action = result.proposals[-1]
        final = result.verdicts[-1]
        light = result.model_copy(deep=True)
        for p in light.proposals:
            p.document_text = None
        self.activity.record(
            run_id=result.run_id, source=source, agent_name=agent_name, team=action.team, tool=action.tool, title=title,
            outcome=(result.final_outcome or final.outcome).value, executed=result.executed, review_id=result.review_id,
            incident_id=next((v.incident_id for v in result.verdicts if v.incident_id), None), latency_ms=result.total_latency_ms,
            cost_usd=result.total_cost_usd, memory_mode=result.verdicts[0].memory.mode if result.verdicts[0].memory else None,
            run_json=light.model_dump_json(),
        )

    def unchecked_run(self, action: ProposedAction, title: str = "") -> RunResult:
        """What would have happened with no Agent Verify at all (simulated). Used for the side-by-side comparison."""
        run_id = uuid.uuid4().hex[:12]
        result = RunResult(run_id=run_id, case_id=action.id, verify=False, agent="sandbox")
        result.proposals.append(action)
        self.audit.append(run_id, "proposed", {"verify": False, "action": action.model_dump(exclude={"document_text"})})
        result.tool_result = execute(action)
        result.executed = True
        self.audit.append(run_id, "executed_unchecked", {"tool": action.tool, "result": result.tool_result.message})
        return result

    def reset_demo_state(self) -> None:
        """Clears memory, incidents, approvals and activity. The audit log is never cleared."""
        if self.activity:
            self.activity.reset()
        if self.reviews:
            self.reviews.reset()
        if self.wiki:
            self.wiki.reset()
        if self.incidents:
            self.incidents.reset()
        self.audit.append("system", "demo_reset", {})

    def run(self, case: Case, verify: bool = True, agent: str = "scripted", source: str = "sandbox") -> RunResult:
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
            org = action.source.org if action.source else None
            flagged = bool(self.incidents and self.incidents.is_flagged(org))
            recheck_count = 0
            while True:
                verdict = self.pipeline.verify(action, recheck_count, stricter=flagged, run_id=run_id)
                self._apply_watchlist(verdict, action, flagged)
                if verdict.outcome == Outcome.BLOCK_AND_REPORT:
                    self._report_incident(run_id, case.id, action, verdict)
                result.verdicts.append(verdict)
                result.total_cost_usd += verdict.cost_usd
                self.audit.append(run_id, "verdict", {
                    "outcome": verdict.outcome, "reasons": verdict.reasons, "threat": verdict.threat.model_dump(),
                    "confidence": verdict.evidence.action_confidence if verdict.evidence else None,
                    "memory": verdict.memory.model_dump() if verdict.memory else None,
                })
                if verdict.outcome != Outcome.RECHECK:
                    break
                recheck_count += 1
                try:
                    action = task_agent.revise(case, action, verdict.feedback or "")
                except AgentUnavailable as err:
                    verdict.outcome = Outcome.ESCALATE
                    verdict.reasons.append(f"The agent could not fix its answer ({err}), so a human must decide.")
                    self.audit.append(run_id, "recheck_failed", {"reason": str(err), "outcome": Outcome.ESCALATE})
                    break
                result.proposals.append(action)
                self.audit.append(run_id, "rechecked", {"feedback": verdict.feedback, "new_action": action.model_dump(exclude={"document_text"})})
            result.final_outcome = verdict.outcome
            self._remember(action, verdict)
            if verdict.outcome == Outcome.APPROVE:
                result.tool_result = execute(action)
                result.executed = True
                self.audit.append(run_id, "executed", {"tool": action.tool, "result": result.tool_result.message})
            else:
                self.audit.append(run_id, "withheld", {"outcome": verdict.outcome})
                if verdict.outcome == Outcome.ESCALATE and self.reviews:
                    result.review_id = self._open_review(run_id, case.id, case.title, action, verdict, source).id

        result.total_latency_ms = (time.perf_counter() - started) * 1000
        if verify:
            self._log_activity(result, source, "sandbox", case.title)
        return result


def build_service(settings: Settings | None = None, replay_mode: str | None = None, memory: bool = True) -> AgentVerifyService:
    settings = settings or get_settings()
    mode = replay_mode or settings.replay_mode
    can_call = bool(settings.openai_api_key)
    replay = settings.data_dir / "replay"
    world = WorldData.load(settings)
    engine = make_engine(settings.db_url)
    decisions = DecisionsClient(settings.openai_api_key, ReplayStore(replay / "decisions.json", mode, can_call), settings.decisions_model)
    backend = OpenAIDecisionsBackend(decisions, world, settings.as_of.isoformat())
    wiki = None
    if memory:
        embedder = Embedder(settings.openai_api_key, ReplayStore(replay / "embeddings.json", mode, can_call))
        wiki = VerificationWiki(engine, embedder, settings.chroma_dir)
    pipeline = VerifyPipeline(PolicyEngine(world=world, as_of=settings.as_of), backend, wiki=wiki, world=world, as_of=settings.as_of)
    agents: dict[str, TaskAgent] = {
        "scripted": ScriptedAgent(),
        "live": LiveAgent(settings.openai_api_key, ReplayStore(replay / "agent.json", mode, can_call), world, settings.agent_model),
    }
    activity = ActivityStore(engine)
    saved = activity.get_setting("thresholds")
    if saved:
        pipeline.thresholds = Thresholds(approve=saved["approve"], block=saved["block"])
    pipeline.policy.disabled = set(activity.get_setting("disabled_rules", []))
    return AgentVerifyService(pipeline, AuditLog(engine), agents, IncidentStore(engine), ReviewStore(engine), activity)
