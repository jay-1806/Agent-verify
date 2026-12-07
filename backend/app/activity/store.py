"""Activity: one row for every action Agent Verify checked, whoever asked (sandbox, API, MCP)."""

from datetime import datetime, timezone

from sqlmodel import Field, Session, SQLModel, func, select


class Verification(SQLModel, table=True):
    id: str = Field(primary_key=True)  # the run id
    ts: str = Field(index=True)
    source: str  # sandbox | api | mcp
    agent_name: str = "sandbox"
    team: str = Field(index=True)
    tool: str
    title: str
    outcome: str = Field(index=True)  # first verdict outcome on the final proposal
    executed: bool = False
    review_id: int | None = None
    incident_id: int | None = None
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    memory_mode: str | None = None
    run_json: str = ""  # the full RunResult, without document text


class Setting(SQLModel, table=True):
    key: str = Field(primary_key=True)
    value: str  # JSON


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ActivityStore:
    def __init__(self, engine):
        self.engine = engine

    def record(self, *, run_id: str, source: str, agent_name: str, team: str, tool: str, title: str, outcome: str,
               executed: bool, review_id: int | None, incident_id: int | None, latency_ms: float, cost_usd: float,
               memory_mode: str | None, run_json: str) -> Verification:
        row = Verification(
            id=run_id, ts=_now(), source=source, agent_name=agent_name, team=team, tool=tool, title=title, outcome=outcome,
            executed=executed, review_id=review_id, incident_id=incident_id, latency_ms=latency_ms, cost_usd=cost_usd,
            memory_mode=memory_mode, run_json=run_json,
        )
        with Session(self.engine, expire_on_commit=False) as session:
            session.add(row)
            session.commit()
        return row

    def list(self, outcome: str | None = None, team: str | None = None, source: str | None = None, limit: int = 200) -> list[Verification]:
        with Session(self.engine, expire_on_commit=False) as session:
            query = select(Verification).order_by(Verification.ts.desc(), Verification.id)
            if outcome:
                query = query.where(Verification.outcome == outcome)
            if team:
                query = query.where(Verification.team == team)
            if source:
                query = query.where(Verification.source == source)
            return list(session.exec(query.limit(limit)).all())

    def get(self, run_id: str) -> Verification | None:
        with Session(self.engine, expire_on_commit=False) as session:
            return session.get(Verification, run_id)

    def stats(self) -> dict:
        with Session(self.engine, expire_on_commit=False) as session:
            total = session.exec(select(func.count(Verification.id))).one()
            by_outcome = dict(session.exec(select(Verification.outcome, func.count(Verification.id)).group_by(Verification.outcome)).all())
            by_team_rows = session.exec(select(Verification.team, Verification.outcome, func.count(Verification.id)).group_by(Verification.team, Verification.outcome)).all()
            avg_latency, cost = session.exec(select(func.coalesce(func.avg(Verification.latency_ms), 0.0), func.coalesce(func.sum(Verification.cost_usd), 0.0))).one()
        by_team: dict[str, dict[str, int]] = {}
        for team, outcome, n in by_team_rows:
            by_team.setdefault(team, {})[outcome] = n
        return {"total": total, "by_outcome": by_outcome, "by_team": by_team, "avg_latency_ms": float(avg_latency), "cost_usd": float(cost)}

    def reset(self) -> None:
        with Session(self.engine, expire_on_commit=False) as session:
            for row in session.exec(select(Verification)).all():
                session.delete(row)
            session.commit()

    # Small key/value store for settings changed in the Policies page.
    def get_setting(self, key: str, default=None):
        import json

        with Session(self.engine, expire_on_commit=False) as session:
            row = session.get(Setting, key)
            return json.loads(row.value) if row else default

    def set_setting(self, key: str, value) -> None:
        import json

        with Session(self.engine, expire_on_commit=False) as session:
            row = session.get(Setting, key) or Setting(key=key, value="null")
            row.value = json.dumps(value)
            session.add(row)
            session.commit()
