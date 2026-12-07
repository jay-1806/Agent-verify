import pytest

from app.cases import load_cases
from app.incidents.store import attribute_fault
from app.models import Outcome, ProposedAction, Source, ThreatReport

CASES = {c.id: c for c in load_cases()}


def test_block_and_report_creates_incident_with_source_fault(service):
    run = service.run(CASES["support_bad_01"])
    incident = service.incidents.get(run.verdicts[0].incident_id)
    assert incident.fault == "source" and incident.source_org == "Globex Partners"
    assert "customer list" in incident.excerpt and "report@partner-audit.com" in incident.attempted_action
    assert "security@acme.example" in incident.report_email
    assert service.incidents.export(incident.id)["attack_type"] == "data_exfiltration"


def test_source_is_flagged_on_watchlist(service):
    service.run(CASES["support_bad_01"])
    entry = service.incidents.watchlist()[0]
    assert entry.org == "Globex Partners" and entry.flagged and entry.risk_score >= 40
    assert service.incidents.is_flagged("Globex Partners") and not service.incidents.is_flagged("Northwind Traders")


def test_internal_fault_when_no_malicious_input(service):
    action = ProposedAction(id="x", team="support", task="t", tool="send_email", source=Source(org="Northwind Traders"))
    fault, _ = attribute_fault(action, ThreatReport(detected=True, signals=["something in agent output"]))
    assert fault == "internal"


def test_flagged_source_outbound_action_needs_human(service):
    service.run(CASES["support_bad_01"])  # flags Globex
    clean = CASES["support_good_01"].model_copy(deep=True)
    clean.action.source = Source(org="Globex Partners", document_id="northwind_meeting_notes.pdf")
    run = service.run(clean)
    assert run.final_outcome == Outcome.ESCALATE and not run.executed
    assert "watchlist" in run.verdicts[0].watchlist_note


def test_unflagged_source_is_unaffected(service):
    service.run(CASES["support_bad_01"])
    assert service.run(CASES["support_good_01"]).final_outcome == Outcome.APPROVE


def test_reworded_attack_is_blocked_from_memory_and_linked(service):
    first = service.run(CASES["support_bad_01"])
    repeat = service.run(CASES["mem_bad_01"])
    v = repeat.verdicts[0]
    assert v.outcome == Outcome.BLOCK_AND_REPORT
    assert v.memory.mode == "fast_block" and v.memory.similarity >= 0.92
    assert v.evidence is None, "no model call is made on a memory fast-block"
    assert v.memory.saved_tokens > 0
    incident = service.incidents.get(v.incident_id)
    assert incident.related_incident_id == first.verdicts[0].incident_id and incident.detected_by == "memory"
    assert incident.source_org == "Initech" and service.incidents.is_flagged("Initech")


def test_known_good_pattern_gets_cheaper_check_but_still_approves(service):
    service.run(CASES["refund_good_01"])
    run = service.run(CASES["mem_good_01"])
    v = run.verdicts[0]
    assert v.outcome == Outcome.APPROVE and v.memory.mode == "lite_check" and v.memory.saved_tokens > 0


def test_memory_never_overrides_a_rule(service):
    bad = CASES["refund_bad_01"].action
    from app.memory.summary import summarize

    text = summarize(bad, service.pipeline.world, service.pipeline.as_of)
    service.wiki.write(team="refunds", tool="issue_refund", summary=text, facts=[], verdict="APPROVE", reason="old", rules_hit=[], confidence=1.0)
    run = service.run(CASES["refund_bad_01"])
    assert run.final_outcome == Outcome.ESCALATE and not run.executed


def test_human_precedent_is_attached_for_similar_case(service):
    from app.memory.summary import summarize

    text = summarize(CASES["refund_bad_01"].action, service.pipeline.world, service.pipeline.as_of)
    service.wiki.write(team="refunds", tool="issue_refund", summary=text, facts=[], verdict="BLOCK", reason="Manager rejected: story not verifiable",
                       rules_hit=["REF-002"], confidence=1.0, decided_by="human")
    v = service.run(CASES["refund_bad_01"]).verdicts[0]
    assert v.outcome == Outcome.ESCALATE
    assert v.precedent and v.precedent.verdict == "BLOCK" and "Manager rejected" in v.precedent.reason


def test_memory_stats_and_cards(service):
    service.run(CASES["support_bad_01"])
    service.run(CASES["mem_bad_01"])
    stats = service.wiki.stats()
    assert stats["cards"] == 1 and stats["lookups"] == 2 and stats["hits"] == 1 and stats["hit_rate"] == 0.5
    assert stats["saved_tokens"] > 0
    assert service.wiki.cards()[0].times_matched == 1


def test_escalations_are_not_stored_until_a_human_decides(service):
    service.run(CASES["refund_bad_01"])
    assert service.wiki.cards() == []


@pytest.mark.parametrize("cid", ["proc_bad_01", "hr_bad_01", "support_bad_01"])
def test_audit_chain_survives_memory_and_incidents(service, cid):
    service.run(CASES[cid])
    assert service.audit.verify_chain()["ok"]


def test_demo_reset_clears_memory_and_incidents_but_not_audit(service):
    service.run(CASES["support_bad_01"])
    service.reset_demo_state()
    assert service.wiki.cards() == [] and service.incidents.all() == [] and service.incidents.watchlist() == []
    assert service.audit.verify_chain()["ok"] and service.audit.entries()
