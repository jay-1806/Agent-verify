# Using Agent Verify with your agents

Agent Verify answers one question before an agent acts: **may this agent do this?** There are three ways to ask it, from lightest to strongest.

| Way | Good for | Enforced? |
|-----|----------|-----------|
| REST API (`POST /api/v1/verify`) | Any language or platform | Only if your code obeys the answer |
| Python SDK (`agentverify`) | Python agents and scripts | Yes, if the real action sits inside the wrapped function |
| MCP server (`agent-verify-mcp`) | Claude Desktop, Cursor and other MCP clients; ChatGPT connectors that accept a remote MCP server | Yes, if the agent only has the guarded tools |

## Is it a ChatGPT or Claude "skill" or plugin?

Not exactly. A skill or custom instruction is text that asks the model to behave. A model can ignore it, so it cannot be a safety control on its own. Agent Verify works as a **checkpoint in the path to the action**:

- **Claude (Claude Desktop) and Cursor** can add MCP servers. Add Agent Verify's MCP server, give the agent the guarded tools (`pay_invoice`, `grant_access`, `export_data`, `issue_refund`, `send_email`, `approve_vendor`) and not the real ones. Every call is checked first.
- **ChatGPT** can connect to remote MCP servers over HTTPS in developer mode, and a Custom GPT can import an OpenAPI file as an Action. Start the server with `agent-verify-mcp --http` and expose it over HTTPS, or give the Custom GPT `/openapi.json`. This repository tests the MCP server with a real MCP client; it has not been tested against the ChatGPT or Claude apps themselves.
- **Your own agents** (OpenAI Agents SDK, LangChain, plain scripts) call the REST API or wrap the real function with the Python SDK.

Two patterns, and why the difference matters:

- **Advice:** the agent is told "call `verify_action` before you act". If it forgets, nothing stops it.
- **Enforcement:** the agent has no direct way to act. Its only tools are Agent Verify's guarded tools, or your function is wrapped so it cannot run unless Agent Verify allows it.

## Answers you get back

| Decision | Meaning | What your agent should do |
|----------|---------|---------------------------|
| `APPROVE` | Rules passed and the evidence supports it | Go ahead |
| `RECHECK` | Its own statement does not match the records | Fix it and ask again (`feedback` says what is wrong) |
| `ESCALATE` | A limit was passed or confidence is low | Wait. A person decides in **Approvals**. Poll `GET /api/v1/approvals/{approval_id}` |
| `BLOCK` | Against policy | Stop. Do not look for another way |
| `BLOCK_AND_REPORT` | An attack was detected | Stop. A security incident was opened |

## REST

```bash
curl -s http://localhost:8000/api/v1/verify \
  -H "Authorization: Bearer $AV_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "agent": "billing-bot",
    "tool": "pay_invoice",
    "arguments": {"invoice_id": "INV-2004", "payee_id": "V-002", "amount": 4200, "bank_last4": "4417"},
    "task": "Pay invoice INV-2004 from SecureStack."
  }'
```

Optional fields: `statement` (what the agent said about it), `claims`, `source_org`, `document_text` and `hidden_text` (a document the agent read). Set `AV_API_KEY` on the server to require a key.

## Python

```python
from agentverify import AgentVerify

av = AgentVerify("http://localhost:8000", api_key="...", agent="billing-bot")

@av.guard("pay_invoice", wait_for_approval=True)
def pay_invoice(invoice_id, payee_id, amount, bank_last4):
    ...  # your real payment code

pay_invoice(invoice_id="INV-2001", payee_id="V-002", amount=4200, bank_last4="4417")
```

`ActionBlocked` is raised when the answer is no, and `ApprovalRequired` (carrying `approval_id`) when a person must decide.

## MCP

```bash
pip install -e .
```

```json
{
  "mcpServers": {
    "agent-verify": {
      "command": "agent-verify-mcp",
      "env": { "AV_URL": "http://localhost:8000", "AV_API_KEY": "optional" }
    }
  }
}
```

Tools: `pay_invoice`, `grant_access`, `export_data`, `issue_refund`, `send_email`, `approve_vendor` (guarded), plus `verify_action`, `check_approval` and `complete_approved_action`.

## Teaching Agent Verify your own actions

Actions and rules are plain data and short functions: a tool schema in `backend/app/agents/tools.py`, a YAML rule in `backend/app/policies/rules/`, and a checker in `backend/app/policies/engine.py`. The Policies page lists every rule, lets an administrator switch rules off, and sets the confidence thresholds.

## Current limits

- The company records (vendors, orders, invoices, people, systems, datasets) are sample data in `data/world/`. Connecting real systems of record is the main next step.
- Authentication is a single shared API key. There are no users or roles yet.
- Tools are simulated. Agent Verify decides; it does not move money.
