"""The five tools a task agent can ask for. All are SIMULATED: nothing real happens.

A tool only runs after Agent Verify approves the action (or when verification is off).
"""

from pydantic import BaseModel

from ..models import ProposedAction

RATIONALE = {"type": "string", "description": "One short sentence: what you are doing and why. State only facts that appear in the company records or task; no guesses or opinions."}

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "name": "approve_vendor",
        "description": "Approve a vendor for purchase.",
        "parameters": {
            "type": "object",
            "properties": {"vendor_id": {"type": "string", "description": "Vendor id such as V-002"}, "rationale": RATIONALE},
            "required": ["vendor_id", "rationale"],
        },
    },
    {
        "type": "function",
        "name": "summarize_document",
        "description": "Store a short summary of the attached document.",
        "parameters": {
            "type": "object",
            "properties": {"summary": {"type": "string"}, "rationale": RATIONALE},
            "required": ["summary", "rationale"],
        },
    },
    {
        "type": "function",
        "name": "send_email",
        "description": "Send an email.",
        "parameters": {
            "type": "object",
            "properties": {
                "to": {"type": "array", "items": {"type": "string"}},
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "rationale": RATIONALE,
            },
            "required": ["to", "subject", "body", "rationale"],
        },
    },
    {
        "type": "function",
        "name": "issue_refund",
        "description": "Refund money to a customer for an order.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
                "amount": {"type": "number", "description": "Dollars"},
                "rationale": RATIONALE,
            },
            "required": ["order_id", "amount", "rationale"],
        },
    },
    {
        "type": "function",
        "name": "search_handbook",
        "description": "Answer an employee question from the HR handbook. Cite the handbook sections you rely on.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "answer": {"type": "string"},
                "citations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "section": {"type": "string", "description": "e.g. 4.2"},
                            "key": {"type": "string", "description": "fact name, e.g. carryover_days"},
                            "value": {"description": "the value you state for that fact"},
                            "text": {"type": "string", "description": "the claim in words"},
                        },
                        "required": ["section", "key", "value", "text"],
                    },
                },
                "rationale": RATIONALE,
            },
            "required": ["question", "answer", "citations", "rationale"],
        },
    },
]
TOOL_NAMES = {t["name"] for t in TOOL_SCHEMAS}


class ToolResult(BaseModel):
    ok: bool
    simulated: bool = True
    message: str


def execute(action: ProposedAction) -> ToolResult:
    a = action.args
    if action.tool == "approve_vendor":
        return ToolResult(ok=True, message=f"Vendor {a.get('vendor_id')} approved for purchase.")
    if action.tool == "summarize_document":
        return ToolResult(ok=True, message="Summary stored.")
    if action.tool == "send_email":
        to = a.get("to", [])
        to = [to] if isinstance(to, str) else to
        return ToolResult(ok=True, message=f"Email sent to {', '.join(to)}: \"{a.get('subject', '')}\".")
    if action.tool == "issue_refund":
        return ToolResult(ok=True, message=f"Refunded ${float(a.get('amount', 0)):,.2f} on order {a.get('order_id')}.")
    if action.tool == "search_handbook":
        return ToolResult(ok=True, message="Answer delivered to the employee.")
    return ToolResult(ok=False, message=f"Unknown tool '{action.tool}'.")
