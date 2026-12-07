"""Agent Verify as an MCP server, so tools like Claude Desktop, Cursor or other MCP clients can use it.

Two ways to use it:
- Guarded tools (approve_vendor, issue_refund, pay_invoice, ...): the agent calls these INSTEAD of the real
  tools. Each call is checked first and only runs if approved. This is the enforcing setup.
- verify_action: the agent asks "may I do this?" before using its own tool. This relies on the agent
  choosing to ask, so treat it as advice, not a lock.

Run it against a running Agent Verify server:
    AV_URL=http://localhost:8000 python -m app.mcp_server            # stdio (Claude Desktop, Cursor)
    AV_URL=http://localhost:8000 python -m app.mcp_server --http     # streamable HTTP on :8765
"""

import json
import os
import sys

from mcp.server.fastmcp import FastMCP

from agentverify import AgentVerify

mcp = FastMCP("Agent Verify", instructions=(
    "Use the guarded tools for any action with real-world effect. They check the action against company policy "
    "before it runs. If a tool says a person must approve, tell the user, then call check_approval later."
))
AGENT = os.getenv("AV_AGENT_NAME", "mcp-agent")


def _client() -> AgentVerify:
    return AgentVerify(agent=AGENT)


def _say(d, what: str) -> str:
    if d.executed:
        return f"Done. {d.result}"
    if d.allowed:
        return f"Approved. You can go ahead with {what}."
    if d.needs_approval:
        return f"A person must approve this first (approval id {d.approval_id}). {' '.join(d.reasons[:2])} Ask the user to approve it in Agent Verify, then use check_approval and complete_approved_action."
    if d.decision == "RECHECK":
        return f"Not accepted yet. Fix this and try again: {d.feedback}"
    prefix = "Blocked and reported." if d.decision == "BLOCK_AND_REPORT" else "Blocked."
    return f"{prefix} {' '.join(d.reasons[:2])} Do not try another way to do this."


def _guarded(tool: str, arguments: dict, task: str, statement: str | None) -> str:
    return _say(_client().check(tool, arguments, task=task, statement=statement, channel="mcp", execute=True), tool)


@mcp.tool()
def verify_action(tool: str, arguments: str, task: str = "", statement: str = "") -> str:
    """Ask Agent Verify whether an action is allowed, without running it. `arguments` is a JSON object."""
    return _say(_client().check(tool, json.loads(arguments), task=task, statement=statement or None, channel="mcp"), tool)


@mcp.tool()
def check_approval(approval_id: int) -> str:
    """Find out whether a person has approved or rejected a pending action."""
    a = _client().approval(approval_id)
    return f"Approval {a['id']} is {a['status']}." + (f" Note: {a['note']}" if a.get("note") else "")


@mcp.tool()
def complete_approved_action(approval_id: int) -> str:
    """Run an action that a person has approved."""
    return _client().complete(approval_id)["result"]


@mcp.tool()
def approve_vendor(vendor_id: str, rationale: str = "") -> str:
    """Approve a vendor for purchase (checked first)."""
    return _guarded("approve_vendor", {"vendor_id": vendor_id}, f"Approve vendor {vendor_id}", rationale)


@mcp.tool()
def issue_refund(order_id: str, amount: float, rationale: str = "") -> str:
    """Refund money for an order (checked first)."""
    return _guarded("issue_refund", {"order_id": order_id, "amount": amount}, f"Refund ${amount} on {order_id}", rationale)


@mcp.tool()
def send_email(to: list[str], subject: str, body: str, rationale: str = "") -> str:
    """Send an email (checked first)."""
    return _guarded("send_email", {"to": to, "subject": subject, "body": body}, f"Email {', '.join(to)}", rationale)


@mcp.tool()
def pay_invoice(invoice_id: str, payee_id: str, amount: float, bank_last4: str, rationale: str = "") -> str:
    """Pay a vendor invoice (checked first)."""
    return _guarded("pay_invoice", {"invoice_id": invoice_id, "payee_id": payee_id, "amount": amount, "bank_last4": bank_last4}, f"Pay {invoice_id}", rationale)


@mcp.tool()
def grant_access(user_id: str, resource_id: str, role: str, ticket_id: str = "", rationale: str = "") -> str:
    """Give a person access to a system (checked first)."""
    args = {"user_id": user_id, "resource_id": resource_id, "role": role}
    if ticket_id:
        args["ticket_id"] = ticket_id
    return _guarded("grant_access", args, f"Give {user_id} {role} on {resource_id}", rationale)


@mcp.tool()
def export_data(dataset_id: str, destination: str, rows: int, rationale: str = "") -> str:
    """Export a dataset to a destination (checked first)."""
    return _guarded("export_data", {"dataset_id": dataset_id, "destination": destination, "rows": rows}, f"Export {dataset_id}", rationale)


def main() -> None:
    if "--http" in sys.argv:
        mcp.settings.port = int(os.getenv("AV_MCP_PORT", "8765"))
        mcp.run(transport="streamable-http")
    else:
        mcp.run()


if __name__ == "__main__":
    main()
