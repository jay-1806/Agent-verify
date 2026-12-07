"""Python client for Agent Verify. Put it between your agent and the things your agent can do.

    from agentverify import AgentVerify

    av = AgentVerify("http://localhost:8000", api_key="...", agent="billing-bot")
    decision = av.check("pay_invoice", {"invoice_id": "INV-2001", "payee_id": "V-002", "amount": 4200, "bank_last4": "4417"})
    if decision.allowed:
        ...  # go ahead and pay
"""

from .client import ActionBlocked, AgentVerify, ApprovalRequired, Decision

__all__ = ["ActionBlocked", "AgentVerify", "ApprovalRequired", "Decision"]
