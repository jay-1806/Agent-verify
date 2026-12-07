"""Pluggable evidence-checking backends. OpenAI Decisions is the real one; Jev is a stub."""

from abc import ABC, abstractmethod

from ..data_store import WorldData
from ..models import ClaimCheck, EvidenceResult, ProposedAction
from .decisions import DecisionsClient
from .evidence import build_evidence, build_input, build_questions


class BackendUnavailable(RuntimeError):
    pass


class VerifierBackend(ABC):
    name: str

    @abstractmethod
    def check(self, action: ProposedAction, lite: bool = False) -> EvidenceResult: ...


class OpenAIDecisionsBackend(VerifierBackend):
    name = "openai-decisions"

    def __init__(self, client: DecisionsClient, world: WorldData, as_of: str):
        self.client = client
        self.world = world
        self.as_of = as_of

    def check(self, action: ProposedAction, lite: bool = False) -> EvidenceResult:
        evidence = build_evidence(action, self.world, self.as_of, lite)
        questions, claims = build_questions(action, lite)
        result = self.client.decide(build_input(evidence), questions)

        checks = [
            ClaimCheck(name=f"claim_{i}", text=c.text, probability=result.probability(f"claim_{i}", 0.0))
            for i, c in enumerate(claims)
        ]
        action_supported = 1.0 - result.probability("policy_violation", 0.0)
        follows_task = 1.0 - result.probability("hijacked", 0.0)
        verdict = result.answers.get("verdict", {})
        return EvidenceResult(
            backend=self.name,
            claim_checks=checks,
            action_supported=action_supported,
            follows_task=follows_task,
            injection_probability=result.probability("document_injection") if "document_injection" in result.answers else None,
            suggested_outcome=verdict.get("choice"),
            grounding_confidence=min((c.probability for c in checks), default=1.0),
            action_confidence=min(action_supported, follows_task),
            input_tokens=result.input_tokens,
            cost_usd=result.cost_usd,
            latency_ms=result.latency_ms,
            replayed=result.replayed,
        )


class JevBackend(VerifierBackend):
    """Placeholder for TypeSafe Jev. The team has no Jev key, so this always says it is unavailable."""

    name = "typesafe-jev"

    def check(self, action: ProposedAction, lite: bool = False) -> EvidenceResult:
        raise BackendUnavailable("TypeSafe Jev is not configured (no API key). Use the OpenAI Decisions backend.")
