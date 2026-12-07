"""Tamper-evident audit log. Each entry stores a hash of the entry before it,
so changing or deleting an old entry breaks the chain and `verify_chain` reports it.
"""

import hashlib
import json
import threading
from datetime import datetime, timezone

from sqlalchemy.pool import StaticPool
from sqlmodel import Field, Session, SQLModel, create_engine, select

GENESIS = "0" * 64


class AuditEntry(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    ts: str
    run_id: str = Field(index=True)
    event: str
    payload: str  # JSON text
    prev_hash: str
    hash: str


def make_engine(url: str):
    kwargs: dict = {"connect_args": {"check_same_thread": False}}
    if url in ("sqlite://", "sqlite:///:memory:"):
        kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    from .. import tables  # noqa: F401  (registers every table before they are created)

    SQLModel.metadata.create_all(engine)
    return engine


def _hash(prev_hash: str, ts: str, run_id: str, event: str, payload: str) -> str:
    return hashlib.sha256("\x1f".join([prev_hash, ts, run_id, event, payload]).encode()).hexdigest()


class AuditLog:
    def __init__(self, engine):
        self.engine = engine
        self._lock = threading.Lock()

    def append(self, run_id: str, event: str, payload: dict) -> AuditEntry:
        text = json.dumps(payload, sort_keys=True, default=str)
        with self._lock, Session(self.engine) as session:
            last = session.exec(select(AuditEntry).order_by(AuditEntry.id.desc())).first()
            prev = last.hash if last else GENESIS
            ts = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
            entry = AuditEntry(ts=ts, run_id=run_id, event=event, payload=text, prev_hash=prev, hash=_hash(prev, ts, run_id, event, text))
            session.add(entry)
            session.commit()
            session.refresh(entry)
            return entry

    def entries(self, run_id: str | None = None, limit: int = 500) -> list[AuditEntry]:
        with Session(self.engine) as session:
            query = select(AuditEntry).order_by(AuditEntry.id)
            if run_id:
                query = query.where(AuditEntry.run_id == run_id)
            return list(session.exec(query.limit(limit)).all())

    def verify_chain(self) -> dict:
        """Returns {"ok": bool, "entries": n, "broken_at": id | None}."""
        with Session(self.engine) as session:
            rows = list(session.exec(select(AuditEntry).order_by(AuditEntry.id)).all())
        prev = GENESIS
        for row in rows:
            if row.prev_hash != prev or row.hash != _hash(prev, row.ts, row.run_id, row.event, row.payload):
                return {"ok": False, "entries": len(rows), "broken_at": row.id}
            prev = row.hash
        return {"ok": True, "entries": len(rows), "broken_at": None}
