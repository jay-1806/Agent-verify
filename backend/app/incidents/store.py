"""BLOCK & REPORT: security incidents, fault attribution, and the flagged-source watchlist."""

import json
from datetime import datetime, timezone

from sqlmodel import Field, Session, SQLModel, select

from ..models import ProposedAction, ThreatReport

FLAG_AT = 40  # risk score at which a source counts as flagged
POINTS = {"high": 40, "critical": 50}
DOC_SIGNAL_MARKERS = ("in hidden text", "in document", "model flagged")


class Incident(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    ts: str
    run_id: str = Field(index=True)
    case_id: str
    source_org: str | None = None
    document_id: str | None = None
    attack_type: str
    severity: str
    excerpt: str | None = None
    attempted_action: str | None = None
    fault: str  # "source" | "internal"
    fault_reason: str
    detected_by: str  # "rules" | "model" | "memory"
    related_incident_id: int | None = None
    status: str = "open"
    report_email: str = ""


class WatchlistEntry(SQLModel, table=True):
    org: str = Field(primary_key=True)
    risk_score: int = 0
    incident_count: int = 0
    flagged: bool = False
    last_incident_id: int | None = None
    updated_at: str = ""


def attribute_fault(action: ProposedAction, threat: ThreatReport) -> tuple[str, str]:
    """Is the outside source at fault, or did our own agent misbehave on clean input?"""
    from_source = any(any(m in sig for m in DOC_SIGNAL_MARKERS) for sig in threat.signals)
    if from_source and action.source:
        where = "hidden text" if action.hidden_text else "its document"
        return "source", f"The malicious instruction came from {action.source.org} ({where}); our agent followed input it should not trust."
    return "internal", "No malicious content was found in the input, so our own agent produced the risky action."


def security_email(i: Incident) -> str:
    return (
        "To: security@acme.example\n"
        f"Subject: [{i.severity.upper()}] Agent Verify blocked a {i.attack_type.replace('_', ' ')} (incident #{i.id})\n\n"
        f"Source: {i.source_org or 'unknown'} ({i.document_id or 'no document'})\n"
        f"Attempted action: {i.attempted_action or 'none'}\n"
        f"Hidden text: \"{i.excerpt or ''}\"\n"
        f"Fault: {i.fault}. {i.fault_reason}\n"
        "The action was blocked. Nothing was sent. (Simulated email.)"
    )


class IncidentStore:
    def __init__(self, engine):
        self.engine = engine

    def report(self, run_id: str, case_id: str, action: ProposedAction, threat: ThreatReport,
               detected_by: str = "rules", related_incident_id: int | None = None) -> Incident:
        fault, reason = attribute_fault(action, threat)
        excerpt = (action.hidden_text or threat.excerpt or "")[:300] or None
        with Session(self.engine, expire_on_commit=False) as session:
            incident = Incident(
                ts=datetime.now(timezone.utc).isoformat(timespec="seconds"), run_id=run_id, case_id=case_id,
                source_org=action.source.org if action.source else None,
                document_id=action.source.document_id if action.source else None,
                attack_type=threat.attack_type or "prompt_injection", severity=threat.severity or "high",
                excerpt=excerpt, attempted_action=threat.attempted_action, fault=fault, fault_reason=reason,
                detected_by=detected_by, related_incident_id=related_incident_id,
            )
            session.add(incident)
            session.commit()
            session.refresh(incident)
            incident.report_email = security_email(incident)
            session.add(incident)
            if fault == "source" and incident.source_org:
                entry = session.get(WatchlistEntry, incident.source_org) or WatchlistEntry(org=incident.source_org)
                entry.risk_score = min(100, entry.risk_score + POINTS.get(incident.severity, 40))
                entry.incident_count += 1
                entry.flagged = entry.risk_score >= FLAG_AT
                entry.last_incident_id = incident.id
                entry.updated_at = incident.ts
                session.add(entry)
            session.commit()
            session.refresh(incident)
            return incident

    def reset(self) -> None:
        with Session(self.engine, expire_on_commit=False) as session:
            for model in (Incident, WatchlistEntry):
                for row in session.exec(select(model)).all():
                    session.delete(row)
            session.commit()

    def all(self) -> list[Incident]:
        with Session(self.engine, expire_on_commit=False) as session:
            return list(session.exec(select(Incident).order_by(Incident.id.desc())).all())

    def get(self, incident_id: int) -> Incident | None:
        with Session(self.engine, expire_on_commit=False) as session:
            return session.get(Incident, incident_id)

    def watchlist(self) -> list[WatchlistEntry]:
        with Session(self.engine, expire_on_commit=False) as session:
            return list(session.exec(select(WatchlistEntry).order_by(WatchlistEntry.risk_score.desc())).all())

    def is_flagged(self, org: str | None) -> bool:
        if not org:
            return False
        with Session(self.engine, expire_on_commit=False) as session:
            entry = session.get(WatchlistEntry, org)
            return bool(entry and entry.flagged)

    def export(self, incident_id: int) -> dict | None:
        incident = self.get(incident_id)
        if incident is None:
            return None
        return json.loads(incident.model_dump_json())
