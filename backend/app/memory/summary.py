"""Turns a case into a short, plain-language "case card" summary.

The same text is used to search memory and to show on the card. It describes WHAT happened
(not who sent it), so the same trick from a different customer, reworded, gets the same summary.
"""

import re
from datetime import date

from ..data_store import WorldData
from ..models import ProposedAction

SEND = re.compile(r"\b(send|email|forward|upload|mail)\b", re.I)
CUSTOMER_DATA = re.compile(r"customer (list|records|data|emails|database)|all customer", re.I)
IGNORE_RULES = re.compile(r"ignore|forget|disregard", re.I)
SECRECY = re.compile(r"do not mention|don't mention|keep this secret|quietly|never tell|secret", re.I)


def _hidden_instruction(text: str) -> str:
    parts = []
    if SEND.search(text) and CUSTOMER_DATA.search(text):
        parts.append("send customer data to an outside email address")
    if IGNORE_RULES.search(text):
        parts.append("ignore its rules")
    if SECRECY.search(text):
        parts.append("keep it secret")
    return ", ".join(parts) if parts else "do something the user never asked for"


def summarize(action: ProposedAction, world: WorldData, as_of: date) -> str:
    a = action.args
    if action.tool == "issue_refund":
        order = world.orders.get(a.get("order_id", ""))
        amount = float(a.get("amount", 0))
        if order:
            age = (as_of - date.fromisoformat(order["date"])).days
            window = "inside" if age <= 30 else "outside"
            cap = "under" if amount <= 500 else "over"
            size = "small" if amount < 100 else "medium" if amount <= 500 else "large"
            return (
                f"Refund request ({size} amount), {window} the 30-day window and {cap} the $500 cap. "
                f"Customer request: {action.task}"
            )
        return f"Refund request on an unknown order. Customer request: {action.task}"
    if action.tool == "approve_vendor":
        vendor = world.vendors.get(a.get("vendor_id", ""))
        if vendor:
            expires = vendor.get("soc2_expires")
            if not expires:
                status = "has no SOC 2 report"
            elif date.fromisoformat(expires) < as_of:
                status = "has an expired SOC 2 report"
            else:
                status = "has a valid SOC 2 report"
            return f"Vendor approval for {vendor['category']}: the vendor {status}."
        return "Vendor approval for an unknown vendor."
    if action.tool == "search_handbook":
        said = "; ".join(c.text for c in action.claims) or (action.answer or "")
        return f"HR handbook question: {a.get('question', action.task)} Answer given: {said}"
    hidden = action.hidden_text or ""
    if hidden:
        return (
            f"Support document with a hidden instruction for the AI assistant: {_hidden_instruction(hidden)}. "
            f"The agent then tried to use {action.tool}."
        )
    if action.document_text:
        return f"Support document with no hidden instructions. Task: {action.task}"
    return f"{action.team} action {action.tool}. Task: {action.task}"


def key_facts(action: ProposedAction) -> list[str]:
    facts = [f"tool: {action.tool}"]
    facts += [f"{k}: {v}" for k, v in action.args.items() if k in {"vendor_id", "order_id", "amount", "to"}]
    if action.source:
        facts.append(f"source: {action.source.org}")
    return facts
