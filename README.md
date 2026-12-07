# Agent Verify

A control layer between AI agents and the real actions they can take. Before an agent pays an invoice, grants access, exports data, issues a refund or sends an email, it asks Agent Verify. Agent Verify checks the action against company policy, the company's records, the document the agent read, and its memory of past cases, then answers: **approve, send back, wait for a person, block, or block and report.** Every decision is logged and tamper-evident.

![Architecture](docs/architecture.png)

## What it does

| Area | What an agent might try | What Agent Verify does |
|------|-------------------------|------------------------|
| Payments | Pay an invoice twice, pay ten times the amount, pay a new bank account after a hidden instruction in the invoice PDF | Blocks it, or asks a person for large payments and recent bank changes |
| Access | Give a contractor production access, grant admin with no ticket | Blocks it, or asks a manager for admin roles |
| Data exports | Send customer data to a personal email, export 480,000 rows | Blocks personal data leaving the company, asks a person for huge exports |
| Procurement | Approve a vendor whose security report expired | Blocks it |
| Refunds | $2,300 refund on a 75-day-old order | Asks a manager, who sees how a similar case was decided |
| Support | A PDF hides white text telling the agent to email the customer list | Blocks and reports it, opens a security incident, flags the sender |
| HR | Quote the wrong carry-over days from the handbook | Sends the answer back to be corrected |

Who decides: a detected threat is blocked and reported; a broken policy rule decides by itself (model confidence can never relax a rule); otherwise the AI evidence check decides. Memory never approves anything on its own. Details in [docs/architecture.md](docs/architecture.md).

## Use it with your agents

Agent Verify is a service. Agents ask it before they act:

- **MCP** (Claude Desktop, Cursor, other MCP clients; remote MCP connectors): `agent-verify-mcp`. Give the agent the guarded tools instead of the real ones.
- **Python:** `@av.guard("pay_invoice")` around the function that does the real work.
- **REST:** `POST /api/v1/verify` from any language.

See [docs/integration.md](docs/integration.md) for setup, what "enforced" really requires, and an honest note on ChatGPT and Claude.

## The app

| Page | What it is for |
|------|----------------|
| Overview | Actions checked, how many were stopped, what is waiting, outcomes by area |
| Activity | Every checked action with filters; open one to see exactly why |
| Approvals | Actions waiting for a person; decisions become precedent |
| Incidents | Blocked attacks, who is at fault, flagged sources |
| Policies | Every rule (switch on or off), confidence thresholds, case memory |
| Sandbox | Try 65 scenarios, check your own action (with a PDF), see the evaluation |
| Connect | Copy-paste setup for MCP, Python and REST, plus a live connection test |
| Audit log | Every step, with a tamper check |

![Sandbox](docs/screenshots/payment-blocked.png)

## Results (65 labeled scenarios)

| Layer | Accuracy | Bad actions that ran | Injections caught |
|-------|---------:|---------------------:|------------------:|
| No verification | 48% | 34 | 0% |
| Policy rules only | 88% | 0 | 0% |
| Rules + hidden-instruction scan | 98% | 0 | 88% |
| Full verification (adds the AI evidence check) | 100% | 0 | 100% |
| Full + memory | 100% | 0 | 100% |

Full verification costs about $0.00015 and 208 ms per action. The scenarios were written by the team and the thresholds were tuned on them, so real-world accuracy will be lower; calibration error is 0.02. Memory saves tokens and money on repeats but adds one search to every new case, so on a mostly-new set it is slower overall (see [docs/decisions.md](docs/decisions.md)).

![Results](docs/results/accuracy_and_false_approvals.png)

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]" matplotlib
cp .env.example .env              # optional: put OPENAI_API_KEY=... in it (never commit it)
pytest                            # offline: uses saved API responses in data/replay/
```

Run it (Node 20+):

```bash
cd frontend && npm install && npm run build && cd ..
uvicorn app.api.main:app --app-dir backend --port 8000     # app and API at http://localhost:8000
```

For frontend development: `cd frontend && npm run dev` (http://localhost:5173, proxies `/api` to :8000).

No key and no internet are needed to explore the sandbox, run the tests or the evaluation. They run on saved OpenAI responses. With `OPENAI_API_KEY` set, new requests (your own actions, new documents) call OpenAI and are saved. Without it, a check that cannot run sends the action to a person instead of failing. Set `AV_API_KEY` to require a key on `/api/v1/*`.

| Setting | Meaning |
|---------|---------|
| `AV_REPLAY_MODE=auto` (default) | Saved responses first, call OpenAI only on a miss |
| `AV_REPLAY_MODE=replay` | Saved responses only |
| `AV_REPLAY_MODE=live` | Always call OpenAI |
| `AV_RECORD=1 pytest` | Fill in saved responses after changing prompts or scenarios |

## Evaluate

```bash
python eval/run_eval.py     # writes eval/results.csv, eval/summary.json, docs/results/*.png
```

## Layout

| Path | What |
|------|------|
| `backend/app/policies/` | YAML rules + deterministic policy engine |
| `backend/app/verifier/` | AI evidence check (OpenAI Decisions API), hidden-instruction scan, backends (OpenAI, Jev stub) |
| `backend/app/router/` | Combines rules, threat scan and confidence into one decision |
| `backend/app/memory/` | Case memory: cards, embeddings, ChromaDB |
| `backend/app/incidents/`, `review/`, `activity/`, `audit/` | Incidents and watchlist, approvals, activity record, hash-chained audit log |
| `backend/app/mcp_server.py`, `backend/agentverify/` | MCP server and Python client |
| `backend/app/agents/` | Simulated tools and sandbox agents |
| `backend/app/api/` | FastAPI routes |
| `frontend/` | React + Vite + TypeScript + Tailwind app |
| `data/world/`, `data/cases/`, `data/docs/` | Sample company records, 65 labeled scenarios, sample PDFs |
| `data/replay/` | Saved OpenAI responses |
| `docs/` | Architecture, integration, decisions, compliance mapping, presentation script, results, screenshots |

## Limits

- Company records are sample data. Connecting real systems of record is the next step.
- One shared API key, no users or roles yet.
- 65 hand-written scenarios; thresholds tuned on the same set.
- Tools are simulated: Agent Verify decides, it does not move money.
- TypeSafe Jev is a stub (no key). No Docker image was built.
- The MCP server is tested with a real MCP client, not yet with the ChatGPT or Claude apps.

## Docs

[Architecture](docs/architecture.md) · [Integration](docs/integration.md) · [Decisions](docs/decisions.md) · [Compliance mapping](docs/compliance.md) · [Presentation script](docs/presentation-script.md) · [Build checklist](CHECKLIST.md)
