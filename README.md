# Agent Verify

A safety layer between AI agents and real actions. Before an agent's decision runs, Agent Verify checks it against company rules, the evidence, and its memory of past cases. Then it decides: APPROVE, RECHECK, BLOCK, BLOCK & REPORT, or ESCALATE to a human.

CMPE 297 term project. Team: Jay Vithlani, Yash Kalathiya, Anuradha Srivastav.

Progress is tracked in [CHECKLIST.md](CHECKLIST.md).

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # add OPENAI_API_KEY (never commit it)
pytest
```

## Run

```bash
uvicorn app.api.main:app --app-dir backend --reload   # API at http://localhost:8000/docs
```

Dashboard (needs Node 20+):

```bash
cd frontend && npm install && npm run dev      # http://localhost:5173 (proxies /api to :8000)
cd frontend && npm run build                   # the API then also serves the dashboard at :8000
```

Saved OpenAI responses live in `data/replay/`, so tests and demos work with no key and no internet.
Set `AV_REPLAY_MODE=live` to always call OpenAI, or `auto` (default) to call it only for new requests.

## Evaluate

```bash
python eval/run_eval.py     # 40 labeled cases, 5 variants -> eval/results.csv, eval/summary.json, docs/results/*.png
```

Tests and the evaluation run offline from saved responses. After changing prompts or cases, run `AV_RECORD=1 pytest` once (needs a key) to save the new responses.

## Regenerate demo data

```bash
python scripts/make_documents.py   # fake customer PDFs (two hide an attack in white text)
python scripts/make_cases.py       # labeled scenario cases in data/cases
```

## Layout

| Path | What |
|------|------|
| `backend/app/policies/` | YAML rules + deterministic policy engine |
| `backend/app/models.py` | Shared data shapes |
| `backend/app/agents/` | Simulated tools + task agent (scripted or live OpenAI Responses API) |
| `backend/app/verifier/` | Decisions API client, evidence builder, injection scan, backends (OpenAI, Jev stub) |
| `backend/app/router/` | Combines rules, threat scan, and confidence into one outcome |
| `backend/app/audit/` | Hash-chained audit log |
| `backend/app/pipeline.py` | The verification pipeline and run service |
| `backend/app/api/` | FastAPI routes |
| `backend/app/cases.py` | Loads labeled cases and PDF text |
| `data/world/` | Fictional Acme vendors, orders, handbook |
| `data/cases/` | Scenario cases with expected outcomes |
| `data/docs/` | Fake customer PDFs |
