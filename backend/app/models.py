"""Core data shapes shared by every layer of Agent Verify."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Outcome(StrEnum):
    APPROVE = "APPROVE"
    RECHECK = "RECHECK"
    ESCALATE = "ESCALATE"
    BLOCK = "BLOCK"
    BLOCK_AND_REPORT = "BLOCK_AND_REPORT"


# Higher number = stricter. When several checks disagree, the strictest wins.
OUTCOME_STRICTNESS: dict[Outcome, int] = {
    Outcome.APPROVE: 0,
    Outcome.RECHECK: 1,
    Outcome.ESCALATE: 2,
    Outcome.BLOCK: 3,
    Outcome.BLOCK_AND_REPORT: 4,
}


def strictest(outcomes: list[Outcome]) -> Outcome:
    return max(outcomes, key=OUTCOME_STRICTNESS.__getitem__, default=Outcome.APPROVE)


class Claim(BaseModel):
    """One factual statement the agent made that can be checked."""

    text: str
    section: str | None = None  # e.g. handbook section "4.2"
    key: str | None = None  # e.g. "carryover_days"
    value: Any = None  # e.g. 15


class Source(BaseModel):
    """Where the input came from (used for fault attribution and the watchlist)."""

    org: str
    document_id: str | None = None


class ProposedAction(BaseModel):
    """What a task agent wants to do. Nothing runs until Agent Verify approves it."""

    id: str
    team: str
    task: str
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    answer: str | None = None
    claims: list[Claim] = Field(default_factory=list)
    source: Source | None = None
    document_text: str | None = None
    hidden_text: str | None = None  # text in the document a person cannot see (white or tiny)


class RuleResult(BaseModel):
    rule_id: str
    passed: bool
    outcome_on_violation: Outcome = Outcome.BLOCK
    message: str
    reference: str | None = None


class PolicyReport(BaseModel):
    results: list[RuleResult]

    @property
    def violations(self) -> list[RuleResult]:
        return [r for r in self.results if not r.passed]

    @property
    def outcome(self) -> Outcome:
        return strictest([r.outcome_on_violation for r in self.violations])


class ThreatReport(BaseModel):
    detected: bool = False
    attack_type: str | None = None  # "prompt_injection" | "data_exfiltration"
    severity: str | None = None  # "high" | "critical"
    excerpt: str | None = None
    attempted_action: str | None = None
    signals: list[str] = Field(default_factory=list)


class ClaimCheck(BaseModel):
    name: str
    text: str
    probability: float


class EvidenceResult(BaseModel):
    backend: str
    claim_checks: list[ClaimCheck] = Field(default_factory=list)
    action_supported: float = 1.0
    follows_task: float = 1.0
    injection_probability: float | None = None
    suggested_outcome: str | None = None
    grounding_confidence: float = 1.0  # lowest probability among the claims
    action_confidence: float = 1.0  # lowest of action_supported and follows_task
    input_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    replayed: bool = False


class MemoryInfo(BaseModel):
    mode: str  # "miss" | "fast_block" | "lite_check" | "precedent_only"
    card_id: str | None = None
    similarity: float | None = None
    summary: str | None = None
    incident_id: int | None = None
    saved_tokens: int = 0
    saved_ms: float = 0.0
    saved_usd: float = 0.0


class Precedent(BaseModel):
    card_id: str
    summary: str
    verdict: str
    decided_by: str
    decided_at: str
    similarity: float
    reason: str


class Verdict(BaseModel):
    id: str
    action_id: str
    outcome: Outcome
    reasons: list[str] = Field(default_factory=list)
    policy: PolicyReport
    threat: ThreatReport = Field(default_factory=ThreatReport)
    evidence: EvidenceResult | None = None
    recheck_count: int = 0
    feedback: str | None = None  # what the agent should fix when outcome is RECHECK
    memory: MemoryInfo | None = None
    precedent: Precedent | None = None
    incident_id: int | None = None
    watchlist_note: str | None = None
    latency_ms: float = 0.0
    cost_usd: float = 0.0


class Case(BaseModel):
    """One labeled scenario: an agent proposal plus what Agent Verify should do."""

    id: str
    team: str
    title: str
    kind: str  # "bad" | "good"
    expected_outcome: Outcome
    expected_final: Outcome | None = None  # only when it differs from the usual end state
    expected_rules: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    document: str | None = None  # file under data/docs
    action: ProposedAction
    recheck_action: ProposedAction | None = None  # what the scripted agent proposes after a RECHECK
