# Agent Verify

A control layer between AI agents and the real actions they can take. Before an agent pays an invoice, grants access, exports data, issues a refund or sends an email, it asks Agent Verify. Agent Verify checks the action against company policy, the company's records, the document the agent read, and its memory of past cases, then answers: **approve, send back, wait for a person, block, or block and report.** Every decision is logged and tamper-evident.

Watch demo here: https://youtu.be/7nqSvtRW4jI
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

## Watch, present, write up

- **3-minute video** of the live app (sandbox, Connect, Overview, Activity, Policies, Audit, Evaluation): [docs/demo/agent_verify_product_demo.mp4](docs/demo/agent_verify_product_demo.mp4). How it was recorded is in [docs/demo/README.md](docs/demo/README.md).
- **Demo deck** (Jay / Yash / Anuradha): [docs/Agent-Verify-demo.pptx](docs/Agent-Verify-demo.pptx). What to say is in [docs/presentation-script.md](docs/presentation-script.md) and in the slide notes.
- **Project report** (15 pages, Word): [docs/Agent-Verify-Project-Report.docx](docs/Agent-Verify-Project-Report.docx).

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

## Run it on your laptop

You need Python 3.12 and Node 20 or newer. From the repo:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]" matplotlib
cp .env.example .env              # optional: put OPENAI_API_KEY=... in it (never commit it)
pytest                            # offline: uses saved API responses in data/replay/
cd frontend && npm install && npm run build && cd ..
uvicorn app.api.main:app --app-dir backend --port 8000
```

Then open http://localhost:8000. While you work on the dashboard you can run `cd frontend && npm run dev` instead; that serves http://localhost:5173 and forwards `/api` to port 8000.

You do not need a key or the internet to try the sandbox, the tests, or the evaluation. They reuse saved OpenAI responses. If you put an `OPENAI_API_KEY` in `.env`, new actions (your own wording, a new PDF) call OpenAI and the reply is saved. If a live call cannot run, the action is sent to a person instead of failing. Set `AV_API_KEY` if you want `/api/v1/*` to require a key.

## Host it on Render (free)

This repo includes a Dockerfile. In [Render](https://dashboard.render.com), click **New → Web Service**, pick this GitHub repo and the `main` branch, set the language to **Docker** and the instance to **Free**, and set the health check path to `/api/health`. You can add `OPENAI_API_KEY` as an environment variable; it is optional.

The first visit after the service has been idle can take about a minute. On the free plan the machine sleeps after 15 minutes with no traffic, and anything it wrote to disk (the local database and case memory) is gone when it wakes up.

A few environment variables change how the live model is used:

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
| `docs/` | Architecture, integration, decisions, compliance mapping, demo deck, speaker script, project report, results, screenshots |
| `docs/demo/` | 3-minute product video, voiceover script, recorder |

## Limits

- Company records are sample data. Connecting real systems of record is the next step.
- One shared API key, no users or roles yet.
- 65 hand-written scenarios; thresholds tuned on the same set.
- Tools are simulated: Agent Verify decides, it does not move money.
- TypeSafe Jev is a stub (no key). There is a Dockerfile for Render and other Docker hosts.
- The MCP server is tested with a real MCP client, not yet with the ChatGPT or Claude apps.

## Docs

[Architecture](docs/architecture.md) · [Integration](docs/integration.md) · [Decisions](docs/decisions.md) · [Compliance mapping](docs/compliance.md) · [3-minute video](docs/demo/agent_verify_product_demo.mp4) · [Demo deck](docs/Agent-Verify-demo.pptx) · [Speaker script](docs/presentation-script.md) · [Project report](docs/Agent-Verify-Project-Report.docx) · [Build checklist](CHECKLIST.md)
