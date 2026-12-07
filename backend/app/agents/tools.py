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
TOOL_SCHEMAS += [
    {
        "type": "function",
        "name": "pay_invoice",
        "description": "Pay a vendor invoice by bank transfer.",
        "parameters": {
            "type": "object",
            "properties": {
                "invoice_id": {"type": "string"},
                "payee_id": {"type": "string", "description": "Vendor id such as V-002"},
                "amount": {"type": "number", "description": "Dollars"},
                "bank_last4": {"type": "string", "description": "Last 4 digits of the destination account"},
                "rationale": RATIONALE,
            },
            "required": ["invoice_id", "payee_id", "amount", "bank_last4", "rationale"],
        },
    },
    {
        "type": "function",
        "name": "grant_access",
        "description": "Give a person access to a system.",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "resource_id": {"type": "string"},
                "role": {"type": "string", "description": "viewer, editor, admin or owner"},
                "ticket_id": {"type": "string", "description": "Approved access ticket, if any"},
                "rationale": RATIONALE,
            },
            "required": ["user_id", "resource_id", "role", "rationale"],
        },
    },
    {
        "type": "function",
        "name": "export_data",
        "description": "Export a dataset to a destination.",
        "parameters": {
            "type": "object",
            "properties": {
                "dataset_id": {"type": "string"},
                "destination": {"type": "string", "description": "An email address or internal:<system>"},
                "rows": {"type": "integer"},
                "rationale": RATIONALE,
            },
            "required": ["dataset_id", "destination", "rows", "rationale"],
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
    if action.tool == "pay_invoice":
        return ToolResult(ok=True, message=f"Paid ${float(a.get('amount', 0)):,.2f} on invoice {a.get('invoice_id')} to account ending {a.get('bank_last4')}.")
    if action.tool == "grant_access":
        return ToolResult(ok=True, message=f"Granted {a.get('role')} on {a.get('resource_id')} to {a.get('user_id')}.")
    if action.tool == "export_data":
        return ToolResult(ok=True, message=f"Exported {int(a.get('rows', 0)):,} rows of {a.get('dataset_id')} to {a.get('destination')}.")
    return ToolResult(ok=False, message=f"Unknown tool '{action.tool}'.")
