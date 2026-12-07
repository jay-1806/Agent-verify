"""Existing local SQLite files keep old columns; create_all does not ALTER them."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.api import main
from app.audit.log import make_engine
from app.config import Settings
from app.pipeline import build_service
from app.review.store import ReviewItem, ReviewStore

# Schema as of Day 4, before source / executed were added on ReviewItem.
OLD_REVIEW_DDL = """
CREATE TABLE reviewitem (
    id INTEGER PRIMARY KEY,
    created_at VARCHAR NOT NULL,
    run_id VARCHAR NOT NULL,
    case_id VARCHAR NOT NULL,
    team VARCHAR NOT NULL,
    title VARCHAR NOT NULL,
    action_json VARCHAR NOT NULL,
    reasons_json VARCHAR NOT NULL,
    precedent_json VARCHAR,
    recommendation VARCHAR,
    status VARCHAR NOT NULL,
    decided_by VARCHAR,
    decision_note VARCHAR,
    decided_at VARCHAR,
    result_message VARCHAR
);
CREATE INDEX ix_reviewitem_run_id ON reviewitem (run_id);
"""


def _old_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(OLD_REVIEW_DDL)
    conn.execute(
        """INSERT INTO reviewitem (created_at, run_id, case_id, team, title, action_json, reasons_json, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            "2026-12-06T00:00:00",
            "run-1",
            "refund_bad_01",
            "refunds",
            "Refund $2,300",
            '{"tool":"issue_refund"}',
            '["over limit"]',
            "pending",
        ),
    )
    conn.commit()
    conn.close()


def test_make_engine_adds_new_review_columns_to_an_old_sqlite_file(tmp_path):
    db = tmp_path / "old.sqlite"
    _old_db(db)
    engine = make_engine(f"sqlite:///{db}")
    with Session(engine) as session:
        item = session.exec(select(ReviewItem)).one()
        assert item.source == "sandbox" and item.executed is False and item.status == "pending"
    store = ReviewStore(engine)
    pending = store.list("pending")
    assert len(pending) == 1
    store.mark_executed(pending[0].id, "done")
    assert store.get(pending[0].id).executed is True


def test_migration_is_idempotent(tmp_path):
    db = tmp_path / "old.sqlite"
    _old_db(db)
    make_engine(f"sqlite:///{db}")
    engine = make_engine(f"sqlite:///{db}")
    with Session(engine) as session:
        assert session.exec(select(ReviewItem)).one().source == "sandbox"


def test_overview_and_reviews_work_on_a_pre_product_database(tmp_path):
    db = tmp_path / "old.sqlite"
    _old_db(db)
    service = build_service(
        Settings(db_url=f"sqlite:///{db}", chroma_dir=tmp_path / "chroma", openai_api_key=None),
        replay_mode="replay",
        memory=False,
    )
    app = main.create_app()
    app.dependency_overrides[main.get_service] = lambda: service
    client = TestClient(app)

    overview = client.get("/api/overview")
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["pending_approvals"] == 1
    assert body["activity"]["total"] == 0

    reviews = client.get("/api/reviews")
    assert reviews.status_code == 200, reviews.text
    row = reviews.json()[0]
    assert row["source"] == "sandbox" and row["executed"] is False and row["status"] == "pending"

    activity = client.get("/api/activity")
    assert activity.status_code == 200 and activity.json() == []
