"""Human review queue: ESCALATE verdicts wait here until a person approves or rejects them."""

from datetime import datetime, timezone

from sqlmodel import Field, Session, SQLModel, select


class ReviewItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: str
    run_id: str = Field(index=True)
    case_id: str
    team: str
    title: str  # one-line summary for the reviewer
    action_json: str  # the proposed action, exactly as the agent wrote it
    reasons_json: str  # why Agent Verify escalated
    precedent_json: str | None = None  # similar case a human decided before
    recommendation: str | None = None  # "approve" | "reject" (from precedent only)
    status: str = "pending"  # pending | approved | rejected
    decided_by: str | None = None
    decision_note: str | None = None
    decided_at: str | None = None
    result_message: str | None = None  # what happened after the decision
    source: str = "sandbox"  # sandbox | api | mcp: who asked
    executed: bool = False  # whether the (simulated) action has run after approval


class ReviewStore:
    def __init__(self, engine):
        self.engine = engine

    def create(self, **fields) -> ReviewItem:
        item = ReviewItem(created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields)
        with Session(self.engine, expire_on_commit=False) as session:
            session.add(item)
            session.commit()
            session.refresh(item)
        return item

    def get(self, item_id: int) -> ReviewItem | None:
        with Session(self.engine, expire_on_commit=False) as session:
            return session.get(ReviewItem, item_id)

    def list(self, status: str | None = None) -> list[ReviewItem]:
        with Session(self.engine, expire_on_commit=False) as session:
            query = select(ReviewItem).order_by(ReviewItem.id.desc())
            if status:
                query = query.where(ReviewItem.status == status)
            return list(session.exec(query).all())

    def decide(self, item_id: int, status: str, decided_by: str, note: str, result_message: str) -> ReviewItem:
        with Session(self.engine, expire_on_commit=False) as session:
            item = session.get(ReviewItem, item_id)
            item.status, item.decided_by, item.decision_note, item.result_message = status, decided_by, note, result_message
            item.decided_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            session.add(item)
            session.commit()
            session.refresh(item)
            return item

    def mark_executed(self, item_id: int, message: str) -> ReviewItem:
        with Session(self.engine, expire_on_commit=False) as session:
            item = session.get(ReviewItem, item_id)
            item.executed = True
            item.result_message = message
            session.add(item)
            session.commit()
            session.refresh(item)
            return item

    def reset(self) -> None:
        with Session(self.engine, expire_on_commit=False) as session:
            for row in session.exec(select(ReviewItem)).all():
                session.delete(row)
            session.commit()
