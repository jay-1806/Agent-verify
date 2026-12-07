import pytest

from app.cases import load_cases
from app.models import Outcome

CASES = {c.id: c for c in load_cases()}


def test_escalation_opens_a_review_item(service):
    run = service.run(CASES["refund_bad_01"])
    assert run.final_outcome == Outcome.ESCALATE and run.review_id
    item = service.reviews.get(run.review_id)
    assert item.status == "pending" and item.case_id == "refund_bad_01"
    assert not run.executed


def test_non_escalations_open_no_review(service):
    service.run(CASES["proc_bad_01"])
    service.run(CASES["refund_good_01"])
    assert service.reviews.list() == []


def test_approving_runs_the_action_and_remembers_it(service):
    run = service.run(CASES["refund_bad_01"])
    item = service.decide_review(run.review_id, "approve", "Verified with the customer.")
    assert item.status == "approved" and "Refunded $2,300.00" in item.result_message
    card = service.wiki.cards()[0]
    assert card.decided_by == "human" and card.verdict == "APPROVE"
    assert "human_decision" in [e.event for e in service.audit.entries(run.run_id)]


def test_rejecting_runs_nothing(service):
    run = service.run(CASES["refund_bad_01"])
    item = service.decide_review(run.review_id, "reject", "Story cannot be verified.")
    assert item.status == "rejected" and "Nothing was executed" in item.result_message
    assert not any(e.event == "executed" for e in service.audit.entries(run.run_id))


def test_a_review_can_only_be_decided_once(service):
    run = service.run(CASES["refund_bad_01"])
    service.decide_review(run.review_id, "reject")
    with pytest.raises(ValueError):
        service.decide_review(run.review_id, "approve")


def test_bad_decision_value_is_rejected(service):
    run = service.run(CASES["refund_bad_01"])
    with pytest.raises(ValueError):
        service.decide_review(run.review_id, "maybe")


def test_manager_rejection_becomes_precedent_for_a_similar_refund(service):
    first = service.run(CASES["refund_bad_01"])
    service.decide_review(first.review_id, "reject", "Manager rejected: story cannot be verified.")
    second = service.run(CASES["refund_bad_02"])
    v = second.verdicts[0]
    assert v.outcome == Outcome.ESCALATE
    assert v.precedent and v.precedent.verdict == "BLOCK" and "Manager rejected" in v.precedent.reason
    item = service.reviews.get(second.review_id)
    assert item.recommendation == "reject" and item.precedent_json


def test_human_approval_does_not_let_a_rule_breaking_action_skip_review(service):
    first = service.run(CASES["refund_bad_01"])
    service.decide_review(first.review_id, "approve", "ok")
    second = service.run(CASES["refund_bad_02"])
    assert second.final_outcome == Outcome.ESCALATE and not second.executed


def test_audit_chain_valid_after_review(service):
    run = service.run(CASES["refund_bad_01"])
    service.decide_review(run.review_id, "approve")
    assert service.audit.verify_chain()["ok"]
