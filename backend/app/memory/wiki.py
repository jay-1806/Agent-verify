"""Verification Wiki: remembers past cases as short "case cards" so similar cases are handled faster.

Cards live in SQLite. Their text is embedded and searched with ChromaDB.
SAFETY RULE: memory can make blocking faster and checks cheaper, never weaker.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import chromadb
from sqlmodel import Field, Session, SQLModel, func, select

from .embeddings import Embedder


class CaseCard(SQLModel, table=True):
    id: str = Field(primary_key=True)
    team: str
    tool: str
    summary: str
    facts: str = "[]"  # JSON list
    verdict: str  # APPROVE | BLOCK | BLOCK_AND_REPORT | ESCALATE ...
    reason: str = ""
    rules_hit: str = "[]"  # JSON list
    decided_by: str = "system"  # system | human
    confidence: float = 0.0
    created_at: str = ""
    times_matched: int = 0
    source_org: str | None = None
    incident_id: int | None = None
    evidence_tokens: int = 0  # what the full check cost when this card was made
    evidence_ms: float = 0.0
    evidence_usd: float = 0.0


class MemoryEvent(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    ts: str
    run_id: str
    card_id: str | None = None
    mode: str  # miss | fast_block | lite_check | precedent_only
    saved_tokens: int = 0
    saved_ms: float = 0.0
    saved_usd: float = 0.0


class Match:
    def __init__(self, card: CaseCard, similarity: float):
        self.card = card
        self.similarity = similarity


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class VerificationWiki:
    def __init__(self, engine, embedder: Embedder, chroma_path: Path):
        self.engine = engine
        self.embedder = embedder
        Path(chroma_path).mkdir(parents=True, exist_ok=True)
        self._chroma = chromadb.PersistentClient(path=str(chroma_path))
        self._col = self._chroma.get_or_create_collection("case_cards", metadata={"hnsw:space": "cosine"})
        self.last_lookup_ms = 0.0

    def _exact(self, summary: str, team: str | None) -> Match | None:
        """The same summary text seen before. No embedding call needed, so this answers in milliseconds."""
        with Session(self.engine, expire_on_commit=False) as session:
            query = select(CaseCard).where(CaseCard.summary == summary).order_by(CaseCard.created_at.desc())
            if team:
                query = query.where(CaseCard.team == team)
            card = session.exec(query).first()
            return Match(card, 1.0) if card else None

    def _has_human_cards(self, team: str | None) -> bool:
        with Session(self.engine, expire_on_commit=False) as session:
            query = select(func.count(CaseCard.id)).where(CaseCard.decided_by == "human")
            if team:
                query = query.where(CaseCard.team == team)
            return session.exec(query).one() > 0

    def lookup(self, summary: str, team: str | None = None, n: int = 3) -> list[Match]:
        """Closest cards first."""
        self.last_lookup_ms = 0.0
        if self._col.count() == 0:
            return []
        exact = self._exact(summary, team)
        if exact and not self._has_human_cards(team):  # human precedents need the full search
            return [exact]
        found = self._col.query(
            query_embeddings=[self.embedder.embed(summary)], n_results=min(n, self._col.count()),
            where={"team": team} if team else None,
        )
        self.last_lookup_ms = self.embedder.last_ms
        matches = []
        with Session(self.engine, expire_on_commit=False) as session:
            for card_id, distance in zip(found["ids"][0], found["distances"][0]):
                card = session.get(CaseCard, card_id)
                if card:
                    matches.append(Match(card, 1.0 - distance))
        if exact and all(m.card.id != exact.card.id for m in matches):
            matches.insert(0, exact)
        return matches

    def write(self, *, team: str, tool: str, summary: str, facts: list[str], verdict: str, reason: str,
              rules_hit: list[str], confidence: float, decided_by: str = "system", source_org: str | None = None,
              incident_id: int | None = None, evidence_tokens: int = 0, evidence_ms: float = 0.0,
              evidence_usd: float = 0.0) -> CaseCard:
        card = CaseCard(
            id=uuid.uuid4().hex[:10], team=team, tool=tool, summary=summary, facts=json.dumps(facts), verdict=verdict,
            reason=reason, rules_hit=json.dumps(rules_hit), decided_by=decided_by, confidence=confidence,
            created_at=_now(), source_org=source_org, incident_id=incident_id, evidence_tokens=evidence_tokens,
            evidence_ms=evidence_ms, evidence_usd=evidence_usd,
        )
        with Session(self.engine, expire_on_commit=False) as session:
            session.add(card)
            session.commit()
        self._col.add(
            ids=[card.id], embeddings=[self.embedder.embed(summary)], documents=[summary],
            metadatas=[{"team": team, "verdict": verdict, "decided_by": decided_by}],
        )
        return card

    def record(self, run_id: str, mode: str, card_id: str | None = None, saved_tokens: int = 0,
               saved_ms: float = 0.0, saved_usd: float = 0.0) -> None:
        with Session(self.engine, expire_on_commit=False) as session:
            session.add(MemoryEvent(ts=_now(), run_id=run_id, card_id=card_id, mode=mode, saved_tokens=saved_tokens,
                                    saved_ms=saved_ms, saved_usd=saved_usd))
            if card_id and mode != "miss":
                card = session.get(CaseCard, card_id)
                if card:
                    card.times_matched += 1
                    session.add(card)
            session.commit()

    def reset(self) -> None:
        with Session(self.engine, expire_on_commit=False) as session:
            for model in (CaseCard, MemoryEvent):
                for row in session.exec(select(model)).all():
                    session.delete(row)
            session.commit()
        self._chroma.delete_collection("case_cards")
        self._col = self._chroma.get_or_create_collection("case_cards", metadata={"hnsw:space": "cosine"})

    def cards(self) -> list[CaseCard]:
        with Session(self.engine, expire_on_commit=False) as session:
            return list(session.exec(select(CaseCard).order_by(CaseCard.created_at.desc())).all())

    def stats(self) -> dict:
        with Session(self.engine, expire_on_commit=False) as session:
            lookups = session.exec(select(func.count(MemoryEvent.id))).one()
            hits = session.exec(select(func.count(MemoryEvent.id)).where(MemoryEvent.mode != "miss")).one()
            tokens, ms, usd = session.exec(
                select(func.coalesce(func.sum(MemoryEvent.saved_tokens), 0), func.coalesce(func.sum(MemoryEvent.saved_ms), 0.0),
                       func.coalesce(func.sum(MemoryEvent.saved_usd), 0.0))
            ).one()
            cards = session.exec(select(func.count(CaseCard.id))).one()
        return {
            "cards": cards, "lookups": lookups, "hits": hits, "hit_rate": (hits / lookups) if lookups else 0.0,
            "saved_tokens": int(tokens), "saved_ms": float(ms), "saved_usd": float(usd),
        }
