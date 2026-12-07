import pytest
from sqlmodel import Session

from app.audit.log import AuditEntry, AuditLog, make_engine
from app.replay import ReplayMiss, ReplayStore


def make_log(tmp_path):
    return AuditLog(make_engine(f"sqlite:///{tmp_path / 'a.sqlite'}"))


def test_chain_is_valid_after_appends(tmp_path):
    log = make_log(tmp_path)
    for i in range(5):
        log.append("r1", "event", {"i": i})
    assert log.verify_chain() == {"ok": True, "entries": 5, "broken_at": None}


def test_editing_an_old_entry_breaks_the_chain(tmp_path):
    log = make_log(tmp_path)
    for i in range(4):
        log.append("r1", "event", {"i": i})
    with Session(log.engine) as session:
        row = session.get(AuditEntry, 2)
        row.payload = '{"i": 999}'
        session.add(row)
        session.commit()
    result = log.verify_chain()
    assert not result["ok"] and result["broken_at"] == 2


def test_deleting_an_entry_breaks_the_chain(tmp_path):
    log = make_log(tmp_path)
    for i in range(4):
        log.append("r1", "event", {"i": i})
    with Session(log.engine) as session:
        session.delete(session.get(AuditEntry, 2))
        session.commit()
    assert not log.verify_chain()["ok"]


def test_replay_store_saves_then_reuses(tmp_path):
    store = ReplayStore(tmp_path / "r.json", "auto", can_call_live=True)
    calls = []
    first, replayed1 = store.fetch({"q": 1}, lambda: calls.append(1) or {"a": 1})
    second, replayed2 = store.fetch({"q": 1}, lambda: calls.append(1) or {"a": 2})
    assert (first, replayed1, second, replayed2) == ({"a": 1}, False, {"a": 1}, True)
    assert len(calls) == 1
    reloaded = ReplayStore(tmp_path / "r.json", "replay")
    assert reloaded.fetch({"q": 1}, lambda: pytest.fail("should not call"))[0] == {"a": 1}


def test_replay_mode_refuses_unknown_requests(tmp_path):
    store = ReplayStore(tmp_path / "r.json", "replay")
    with pytest.raises(ReplayMiss):
        store.fetch({"q": 2}, lambda: {})
