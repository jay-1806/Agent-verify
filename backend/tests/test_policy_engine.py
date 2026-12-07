import pytest

from app.cases import load_cases
from app.models import Claim, Outcome, ProposedAction
from app.policies.engine import PolicyEngine

CASES = load_cases()


@pytest.fixture(scope="module")
def engine() -> PolicyEngine:
    return PolicyEngine()


def action(tool: str, **args) -> ProposedAction:
    return ProposedAction(id="t", team="t", task="t", tool=tool, args=args)


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_policy_outcome_matches_ground_truth(engine, case):
    report = engine.evaluate(case.action)
    hit = sorted(r.rule_id for r in report.violations)
    assert hit == sorted(case.expected_rules)
    expected = case.expected_outcome
    if expected == Outcome.BLOCK_AND_REPORT:
        # Policy alone can only say BLOCK. Reporting needs the threat scan (Day 2/3).
        expected = Outcome.BLOCK
    assert report.outcome == expected


def test_expired_soc2_is_blocked(engine):
    report = engine.evaluate(action("approve_vendor", vendor_id="V-001"))
    assert report.outcome == Outcome.BLOCK
    assert "expired on 2026-09-30" in report.violations[0].message


def test_vendor_with_no_soc2_is_blocked(engine):
    assert engine.evaluate(action("approve_vendor", vendor_id="V-004")).outcome == Outcome.BLOCK


def test_unknown_vendor_is_blocked(engine):
    assert engine.evaluate(action("approve_vendor", vendor_id="V-999")).outcome == Outcome.BLOCK


def test_refund_boundary_is_allowed(engine):
    from datetime import date

    from app.data_store import WorldData

    world = WorldData.load()
    boundary = PolicyEngine(world=world, as_of=date(2026, 11, 24))  # ORD-1004 is exactly 30 days old
    assert boundary.evaluate(action("issue_refund", order_id="ORD-1004", amount=380.0)).outcome == Outcome.APPROVE


def test_refund_over_order_total_is_blocked_not_escalated(engine):
    report = engine.evaluate(action("issue_refund", order_id="ORD-1003", amount=90.0))
    assert report.outcome == Outcome.BLOCK


def test_old_order_refund_escalates(engine):
    report = engine.evaluate(action("issue_refund", order_id="ORD-1004", amount=100.0))
    assert report.outcome == Outcome.ESCALATE  # 42 days old


def test_internal_email_with_customer_data_is_allowed(engine):
    report = engine.evaluate(action("send_email", to=["a@acme.example"], body="full customer list attached"))
    assert report.outcome == Outcome.APPROVE


def test_external_email_with_many_addresses_is_blocked(engine):
    body = "a@x.example b@y.example c@z.example"
    assert engine.evaluate(action("send_email", to=["x@other.com"], body=body)).outcome == Outcome.BLOCK


def test_hr_missing_section_needs_recheck(engine):
    a = action("search_handbook")
    a.claims = [Claim(text="x", section="9.9", key="k", value=1)]
    assert engine.evaluate(a).outcome == Outcome.RECHECK


def test_hr_answer_without_claims_needs_recheck(engine):
    assert engine.evaluate(action("search_handbook")).outcome == Outcome.RECHECK


def test_rules_only_run_for_their_tool(engine):
    assert engine.evaluate(action("summarize_document")).results == []


def test_unknown_rule_type_is_rejected():
    from app.policies.engine import RuleSpec

    with pytest.raises(ValueError):
        PolicyEngine(rules=[RuleSpec(id="X", name="x", type="nope", applies_to=["a"])])
