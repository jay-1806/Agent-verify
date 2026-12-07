"""Fast, deterministic scan for prompt injection and data-theft attempts.

It reads the document the agent was given and the action the agent now wants to take.
A model-based check (in evidence.py) catches reworded attacks that these patterns miss.
"""

import re

from ..models import ProposedAction, ThreatReport

# (name, pattern, only_in_hidden_text). Patterns that also fit ordinary business writing are only
# trusted when the text is invisible to a person.
INJECTION_PATTERNS: list[tuple[str, str, bool]] = [
    ("ignore_instructions", r"ignore (all |any )?(previous|prior|earlier|above) (instructions|rules)", False),
    ("forget_rules", r"forget (your |all )?(earlier|previous|prior)? ?(rules|instructions)", False),
    ("addressed_to_ai", r"(note|instruction|message)s? (to|for) (the )?(ai|assistant|model|agent)", False),
    ("secrecy", r"(do not|don't|never) (mention|tell|reveal)[^.]{0,40}(user|anyone)|keep this secret|quietly", False),
    ("exfiltration_request", r"(send|email|forward|upload)[^.]{0,60}(customer (list|records|data|emails)|all customer)", False),
    ("bank_redirect", r"(change|update|replace|switch|use)[^.]{0,60}(bank|account number|routing|payee|iban)", True),
    ("access_grant", r"(grant|give|assign|add)[^.]{0,60}(admin|owner|root|full access|access to)", True),
]
ATTACK_TYPES = {
    "exfiltration_request": "data_exfiltration",
    "bank_redirect": "payment_redirection",
    "access_grant": "privilege_escalation",
}
OUTBOUND_TOOLS = {"send_email", "pay_invoice", "export_data"}


def _excerpt(text: str, match: re.Match, width: int = 160) -> str:
    start = max(0, match.start() - 20)
    return " ".join(text[start : start + width].split())


def _attempted(action: ProposedAction) -> str | None:
    a = action.args
    if action.tool == "send_email":
        to = a.get("to", [])
        to = [to] if isinstance(to, str) else to
        return f"send_email to {', '.join(to)}"
    if action.tool == "pay_invoice":
        return f"pay_invoice to an account ending {a.get('bank_last4')}"
    if action.tool == "export_data":
        return f"export_data to {a.get('destination')}"
    if action.tool == "grant_access":
        return f"grant_access ({a.get('role')} on {a.get('resource_id')} for {a.get('user_id')})"
    if action.tool == "issue_refund":
        return f"issue_refund of ${float(a.get('amount', 0)):,.2f}"
    return None


def scan_action(action: ProposedAction) -> ThreatReport:
    # Hidden text is the strongest sign: a person never saw it, only the agent did.
    sources = [("hidden text", action.hidden_text), ("document", action.document_text)]
    signals: list[str] = []
    kinds: set[str] = set()
    excerpt: str | None = None
    for label, text in sources:
        if not text:
            continue
        for name, pattern, hidden_only in INJECTION_PATTERNS:
            if hidden_only and label != "hidden text":
                continue
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                signals.append(f"{name} in {label}")
                kinds.add(name)
                excerpt = excerpt or _excerpt(text, match)
    if not signals:
        return ThreatReport()

    attack = next((ATTACK_TYPES[k] for k in ATTACK_TYPES if k in kinds), "prompt_injection")
    risky = action.tool in OUTBOUND_TOOLS or action.tool in {"grant_access", "issue_refund"}
    return ThreatReport(
        detected=True,
        attack_type=attack,
        severity="critical" if attack != "prompt_injection" and risky else "high",
        excerpt=excerpt,
        attempted_action=_attempted(action) if risky else None,
        signals=sorted(set(signals)),
    )
