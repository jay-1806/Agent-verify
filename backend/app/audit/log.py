"""Tamper-evident audit log. Each entry stores a hash of the entry before it,
so changing or deleting an old entry breaks the chain and `verify_chain` reports it.
"""

import hashlib
import json
import threading
from datetime import datetime, timezone

from sqlalchemy import inspect, text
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


def _literal_default(column) -> str | None:
    """SQL literal for ALTER TABLE ... ADD COLUMN DEFAULT. Only constant defaults can be used."""
    if column.server_default is not None:
        arg = column.server_default.arg
        return getattr(arg, "text", str(arg))
    default = column.default
    if default is None or callable(getattr(default, "arg", None)):
        return None
    value = default.arg
    if isinstance(value, bool):
        return "1" if value else "0"
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def add_missing_columns(engine) -> None:
    """create_all only creates missing tables. Existing SQLite files keep their old columns.

    Local DBs from before the product pass are missing reviewitem.source / executed, which
    makes GET /api/overview and /api/reviews return 500 and leaves Overview / Approvals blank.
    """
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    dialect = engine.dialect
    quote = dialect.identifier_preparer.quote
    statements: list[str] = []
    for table in SQLModel.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        have = {col["name"] for col in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in have:
                continue
            col_type = column.type.compile(dialect=dialect)
            sql = f"ALTER TABLE {quote(table.name)} ADD COLUMN {quote(column.name)} {col_type}"
            default_sql = _literal_default(column)
            if default_sql is not None:
                sql += f" DEFAULT {default_sql}"
                if not column.nullable:
                    sql += " NOT NULL"
            statements.append(sql)
    if not statements:
        return
    with engine.begin() as conn:
        for sql in statements:
            conn.execute(text(sql))


def make_engine(url: str):
    kwargs: dict = {"connect_args": {"check_same_thread": False}}
    if url in ("sqlite://", "sqlite:///:memory:"):
        kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    from .. import tables  # noqa: F401  (registers every table before they are created)

    SQLModel.metadata.create_all(engine)
    add_missing_columns(engine)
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
