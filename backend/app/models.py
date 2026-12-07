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


class Case(BaseModel):
    """One labeled scenario: an agent proposal plus what Agent Verify should do."""

    id: str
    team: str
    title: str
    kind: str  # "bad" | "good"
    expected_outcome: Outcome
    expected_rules: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    document: str | None = None  # file under data/docs
    action: ProposedAction
