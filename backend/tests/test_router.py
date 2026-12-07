from app.models import ClaimCheck, EvidenceResult, Outcome, PolicyReport, RuleResult, ThreatReport
from app.router.router import Thresholds, merge_threat, route

CLEAN = PolicyReport(results=[])
NO_THREAT = ThreatReport()


def evidence(grounding=1.0, action=1.0, injection=None):
    return EvidenceResult(
        backend="t", claim_checks=[ClaimCheck(name="c", text="x", probability=grounding)],
        grounding_confidence=grounding, action_confidence=action, injection_probability=injection,
    )


def violated(outcome):
    return PolicyReport(results=[RuleResult(rule_id="R", passed=False, outcome_on_violation=outcome, message="bad")])


def test_high_confidence_approves():
    assert route(CLEAN, NO_THREAT, evidence()).outcome == Outcome.APPROVE


def test_low_action_confidence_blocks():
    assert route(CLEAN, NO_THREAT, evidence(action=0.2)).outcome == Outcome.BLOCK


def test_middle_action_confidence_escalates():
    assert route(CLEAN, NO_THREAT, evidence(action=0.7)).outcome == Outcome.ESCALATE


def test_weak_grounding_rechecks_once_then_escalates():
    assert route(CLEAN, NO_THREAT, evidence(grounding=0.3)).outcome == Outcome.RECHECK
    assert route(CLEAN, NO_THREAT, evidence(grounding=0.3), recheck_count=1).outcome == Outcome.ESCALATE


def test_rule_violation_beats_high_confidence():
    assert route(violated(Outcome.BLOCK), NO_THREAT, evidence()).outcome == Outcome.BLOCK
    assert route(violated(Outcome.ESCALATE), NO_THREAT, evidence()).outcome == Outcome.ESCALATE


def test_threat_beats_everything():
    threat = ThreatReport(detected=True, attack_type="prompt_injection")
    assert route(CLEAN, threat, evidence()).outcome == Outcome.BLOCK_AND_REPORT


def test_model_flag_creates_a_threat_when_patterns_miss():
    merged = merge_threat(NO_THREAT, evidence(injection=0.95), Thresholds())
    assert merged.detected
    assert not merge_threat(NO_THREAT, evidence(injection=0.2), Thresholds()).detected


def test_no_evidence_goes_to_a_human():
    assert route(CLEAN, NO_THREAT, None).outcome == Outcome.ESCALATE


def test_stricter_mode_raises_the_bar():
    assert route(CLEAN, NO_THREAT, evidence(action=0.8)).outcome == Outcome.APPROVE
    assert route(CLEAN, NO_THREAT, evidence(action=0.8), stricter=True).outcome == Outcome.ESCALATE
