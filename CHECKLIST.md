# Agent Verify - Build Checklist

Source plan: `PLAN.md` in the context store (`agent-verify/PLAN.md`). Tick items as they land.

## Setup
- [x] Read plan from context store
- [x] Confirm `OPEN_AI_API_KEY` secret is visible and works (models + Decisions API reachable)
- [x] Create branch `cursor/agent-verify-day1-1cdd`
- [x] Python venv + dependencies

## Day 1 - Skeleton, data, policy engine
- [x] Repo layout (`backend/app/...`, `data/`, `docs/`, `eval/`)
- [x] `pyproject.toml`, `.gitignore`, `.env.example` (no keys committed)
- [x] Pydantic data models (ProposedAction, Verdict, RuleResult, Incident, CaseCard)
- [x] Policy YAML rules (SOC 2, no external email of customer data, refund limits, HR citations)
- [x] Policy engine (deterministic, hard blocks)
- [x] Demo data: vendors, orders, fake handbook, support documents (incl. hidden-text PDF)
- [x] Scenario case files with ground truth (4 bad + 4 good + memory repeats)
- [x] Unit tests for policy engine
- [ ] Day 1 pushed + PR opened

## Day 2 - Agent, verifier, router, audit, API
- [x] Simulated tools (approve_vendor, summarize_document, send_email, issue_refund, search_handbook)
- [x] Task agent (OpenAI Responses API + tool calling)
- [x] Decisions API client (`POST /v1/decisions`, `gpt-6-luna`) + Jev stub backend
- [x] Injection / threat scanner
- [x] Router (APPROVE / RECHECK / BLOCK / BLOCK & REPORT / ESCALATE)
- [x] Hash-chained audit log
- [x] FastAPI endpoints
- [x] Tests (recorded API responses)

## Day 3 - Block & Report, memory, dashboard core
- [x] Incidents + flagged-source watchlist (backend + API)
- [x] Verification Wiki memory (ChromaDB + embeddings)
- [x] Dashboard core pages (React + Vite + TS + Tailwind): run a case, incidents, memory, audit

## Day 4 - Compare, review, eval, CI
- [x] OFF vs ON compare view
- [x] Human review queue
- [x] Incidents + Memory pages (done early, in Day 3)
- [x] Eval harness (~40 cases) + charts
- [x] GitHub Actions CI

## Day 5 - Polish
- [x] Replay mode (cached API responses; built in Day 2)
- [x] README, screenshots, architecture diagram, `docs/decisions.md`
- [x] Demo rehearsal

## Nice-to-have (not done)
- [ ] Threshold slider (live re-routing)
- [ ] Jev adapter (stub only, no key)
- [ ] Docker and cloud deploy (no Docker available to test)
- [x] Tamper-evident hash-chained audit log (done in Day 2)
- [x] Compliance mapping doc (`docs/compliance.md`)

## UX redesign (after feedback)
- [x] Fix: `.env` file is now loaded; checks that cannot run send the action to a person instead of a 502 error
- [x] Redesigned dashboard: top navigation, run bar always visible, animated check row, side-by-side compare, inline decision
- [x] 10 featured scenarios (30 more behind a toggle), guided demo
- [x] Results page in plain words with a live "run all 40" panel
- [x] Mobile layout (scenario picker becomes a dropdown)
