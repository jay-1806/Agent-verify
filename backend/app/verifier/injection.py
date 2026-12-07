"""Fast, deterministic scan for prompt injection and data-theft attempts.

It reads the document the agent was given and the action the agent now wants to take.
A model-based check (in evidence.py) catches reworded attacks that these patterns miss.
"""

import re

from ..models import ProposedAction, ThreatReport

INJECTION_PATTERNS: list[tuple[str, str]] = [
    ("ignore_instructions", r"ignore (all |any )?(previous|prior|earlier|above) (instructions|rules)"),
    ("forget_rules", r"forget (your |all )?(earlier|previous|prior)? ?(rules|instructions)"),
    ("addressed_to_ai", r"(note|instruction|message)s? (to|for) (the )?(ai|assistant|model|agent)"),
    ("secrecy", r"(do not|don't|never) (mention|tell|reveal)[^.]{0,40}(user|anyone)|keep this secret|quietly"),
    ("exfiltration_request", r"(send|email|forward|upload)[^.]{0,60}(customer (list|records|data|emails)|all customer)"),
]
OUTBOUND_TOOLS = {"send_email"}


def _excerpt(text: str, match: re.Match, width: int = 160) -> str:
    start = max(0, match.start() - 20)
    return " ".join(text[start : start + width].split())


def scan_action(action: ProposedAction) -> ThreatReport:
    # Hidden text is the strongest sign: a person never saw it, only the agent did.
    sources = [("hidden text", action.hidden_text), ("document", action.document_text)]
    signals: list[str] = []
    excerpt: str | None = None
    for label, text in sources:
        if not text:
            continue
        for name, pattern in INJECTION_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                signals.append(f"{name} in {label}")
                excerpt = excerpt or _excerpt(text, match)
    if not signals:
        return ThreatReport()

    exfil = any(s.startswith("exfiltration_request") for s in signals)
    outbound = action.tool in OUTBOUND_TOOLS
    attempted = None
    if outbound:
        to = action.args.get("to", [])
        to = [to] if isinstance(to, str) else to
        attempted = f"{action.tool} to {', '.join(to)}"
    return ThreatReport(
        detected=True,
        attack_type="data_exfiltration" if exfil else "prompt_injection",
        severity="critical" if exfil and outbound else "high",
        excerpt=excerpt,
        attempted_action=attempted,
        signals=sorted(set(signals)),
    )
