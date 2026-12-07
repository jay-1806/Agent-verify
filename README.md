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
| `backend/app/cases.py` | Loads labeled cases and PDF text |
| `data/world/` | Fictional Acme vendors, orders, handbook |
| `data/cases/` | Scenario cases with expected outcomes |
| `data/docs/` | Fake customer PDFs |
