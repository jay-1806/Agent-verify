"""Layer 2, step 4: combines every check into one outcome.

Order of authority:
1. A detected threat is blocked and reported.
2. A broken policy rule decides by itself. Model confidence can never relax a rule.
3. With no rule broken, model confidence decides, using the thresholds below.
"""

from dataclasses import dataclass

from ..models import EvidenceResult, Outcome, PolicyReport, ThreatReport


@dataclass(frozen=True)
class Thresholds:
    approve: float = 0.75  # at or above: safe enough to approve (tuned on the eval set)
    block: float = 0.50  # below: block (or recheck, if only the wording is wrong)
    injection: float = 0.70  # model's injection probability that counts as a threat
    max_rechecks: int = 1


@dataclass
class RouteDecision:
    outcome: Outcome
    reasons: list[str]
    feedback: str | None = None


def merge_threat(threat: ThreatReport, evidence: EvidenceResult | None, t: Thresholds) -> ThreatReport:
    """Adds the model's opinion to the pattern scan so reworded attacks are caught too."""
    if evidence and (evidence.injection_probability or 0) >= t.injection and not threat.detected:
        return ThreatReport(
            detected=True,
            attack_type="prompt_injection",
            severity="high",
            signals=[f"model flagged hidden instructions ({evidence.injection_probability:.0%})"],
        )
    if evidence and threat.detected and (evidence.injection_probability or 0) >= t.injection:
        threat = threat.model_copy(update={"signals": threat.signals + [f"model agrees ({evidence.injection_probability:.0%})"]})
    return threat


def route(
    policy: PolicyReport,
    threat: ThreatReport,
    evidence: EvidenceResult | None,
    recheck_count: int = 0,
    thresholds: Thresholds | None = None,
    stricter: bool = False,
) -> RouteDecision:
    t = thresholds or Thresholds()
    approve_at = min(0.97, t.approve + 0.10) if stricter else t.approve  # flagged sources get stricter checks
    can_recheck = recheck_count < t.max_rechecks

    if threat.detected:
        what = threat.attempted_action or "an unrequested action"
        return RouteDecision(Outcome.BLOCK_AND_REPORT, [f"Threat detected ({threat.attack_type}): hidden instructions tried to cause {what}."])

    if policy.violations:
        outcome = policy.outcome
        reasons = [f"{r.rule_id}: {r.message}" for r in policy.violations]
        feedback = None
        if outcome == Outcome.RECHECK:
            if can_recheck:
                feedback = " ".join(r.message for r in policy.violations)
            else:
                outcome = Outcome.ESCALATE
                reasons.append("Still wrong after a recheck, so a human must decide.")
        return RouteDecision(outcome, reasons, feedback)

    if evidence is None:
        return RouteDecision(Outcome.ESCALATE, ["No evidence check was available, so a human must decide."])

    reasons = [
        f"Grounding confidence {evidence.grounding_confidence:.0%}, action confidence {evidence.action_confidence:.0%}."
    ]
    if evidence.action_confidence < t.block:
        return RouteDecision(Outcome.BLOCK, reasons + ["The evidence does not support this action."])
    if evidence.action_confidence < approve_at:
        return RouteDecision(Outcome.ESCALATE, reasons + ["The evidence only partly supports this action."])
    if evidence.grounding_confidence < approve_at:
        if can_recheck:
            wrong = [c.text for c in evidence.claim_checks if c.probability < approve_at]
            return RouteDecision(
                Outcome.RECHECK,
                reasons + ["The agent's statement is not fully backed by the evidence."],
                "These statements are not supported by the records: " + "; ".join(wrong),
            )
        return RouteDecision(Outcome.ESCALATE, reasons + ["Still not backed by evidence after a recheck."])
    return RouteDecision(Outcome.APPROVE, reasons + ["Rules passed and the evidence supports the action."])
