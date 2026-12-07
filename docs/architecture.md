# Architecture

Agent Verify sits between a task agent and the tools it wants to use. Nothing runs until Agent Verify says so.

```mermaid
flowchart TD
    U[User task] --> A[Layer 1: Any agent<br/>OpenAI, Claude, Cursor, your own code]
    A -->|asks first: MCP, Python SDK or REST| V
    subgraph V[Layer 2: Agent Verify]
        direction TB
        M0[0. Memory lookup<br/>Verification Wiki: ChromaDB + embeddings]
        R1[1. Policy rules<br/>deterministic YAML, always run]
        R2[2. Threat scan<br/>patterns + hidden PDF text]
        R3[3. Evidence check<br/>OpenAI Decisions API, gpt-6-luna]
        RT[4. Router<br/>threat > rule > confidence]
        AU[5. Audit log<br/>hash chained + memory write-back]
        M0 --> R1 --> R2 --> R3 --> RT --> AU
    end
    RT -->|APPROVE| T[Simulated tool runs]
    RT -->|RECHECK| A
    RT -->|ESCALATE| H[Human review queue]
    RT -->|BLOCK| X[Nothing runs]
    RT -->|BLOCK and REPORT| I[Security incident + watchlist]
    H -->|approve or reject| T
    H -->|decision saved as precedent| M0
    AU --> D[Overview, Activity, Approvals,<br/>Incidents, Policies, Audit log]
```

## Who decides what

1. A detected threat is blocked and reported. Nothing overrides it.
2. If a policy rule is broken, the rule decides. Model confidence can never relax a rule.
3. With no rule broken, confidence from the evidence check decides: approve at 0.75 or above, recheck once if only the wording is wrong, escalate if unsure, block below 0.50.
4. Memory never approves on its own. It can only make blocking faster and checks cheaper.

## Outcomes

| Outcome | Meaning | What happens |
|---------|---------|--------------|
| APPROVE | Rules pass and evidence supports it | Tool runs (simulated) |
| RECHECK | The agent's statement is wrong | Agent gets the reason and tries once more |
| ESCALATE | A limit was broken or the evidence is unsure | Waits in the human review queue |
| BLOCK | Against policy or unsupported | Nothing runs |
| BLOCK & REPORT | An attack was detected | Nothing runs, incident created, source may be flagged |

## Code map

| Path | Role |
|------|------|
| `backend/app/agents/` | Simulated tools, scripted and live task agents (for the sandbox) |
| `backend/app/mcp_server.py`, `backend/agentverify/` | MCP server and Python client for connecting real agents |
| `backend/app/activity/` | Record of every checked action, settings |
| `backend/app/policies/` | YAML rules and the deterministic engine |
| `backend/app/verifier/` | Decisions API client, evidence builder, injection scan, backends (OpenAI, Jev stub) |
| `backend/app/router/` | Combines all checks into one outcome |
| `backend/app/memory/` | Case cards, embeddings, ChromaDB search |
| `backend/app/incidents/` | Incident records, fault attribution, watchlist |
| `backend/app/review/` | Human review queue |
| `backend/app/audit/` | Hash-chained audit log |
| `backend/app/pipeline.py` | Pipeline and run service |
| `backend/app/evaluation.py` | Evaluation harness |
| `frontend/` | React dashboard |
