# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

"Case File: The Meridian Affair" is a hackathon project (Anthropic Partner Basecamp, Track 02, 60-minute time box). A detective agent (Claude Managed Agents plus a persistent memory store at `/mnt/memory/`) works a fictional jewel theft over three sessions. Its memory files are drawn live as a corkboard. The backend is implemented. `frontend/` is still empty, apart from `.gitkeep`.

Backend scripts run as `python backend/<script>.py` from the repo root and import shared helpers as `from common import ...` (paths, `.ids.json`, the memory snapshot). `app.py` is imported as the package `backend.app`, so it uses `from .common import ...`. Keep both import styles working.

`MASTER_PLAN.md` is the shared spec and the source of truth. `BACKEND_PLAN.md` and `FRONTEND_PLAN.md` are the per-owner briefs. They give file lists, the agent system prompt (verbatim), and the normaliser and animation rules. Read the relevant plan before building. Two people split the work: Back owns `backend/` (and the final README), Front owns `frontend/`. Don't edit the other side's directory.

## Architecture (big picture)

**Record, then replay.** The demo never calls the API live.

1. `backend/run_session.py N` runs a real Managed Agents session (sessions 1→2→3, in order, one shared memory store) and writes raw SDK events to `backend/recordings/raw/sessionN.jsonl` plus `snapshotN.json` (memory dump).
2. `backend/normalize.py` converts raw events offline (no API calls, re-runnable) into contract events in `backend/recordings/norm/sessionN.jsonl`.
3. `backend/app.py` (FastAPI) streams them as SSE at `/api/replay` and statically mounts `case/`, `fixtures/` and `frontend/`.
4. The frontend (no build step: `index.html` plus ES modules, GSAP from a CDN) reduces events into state and renders the board.

**The event contract (MASTER_PLAN §5) is the only interface between Back and Front.** Envelope: `{v:1, seq, session, t, type, data}`. `seq` increases across all three sessions, and `t` is ms since that session started. Types: `session.start`, `doc.loaded`, `memory.read`, `memory.write`, `agent.tool`, `agent.text`, `verdict`, `memory.snapshot`, `session.end`, `error`. Back may add fields but never rename them. Front must ignore unknown types and fields. The `verdict` event is the authoritative board state (meters, statuses, strings, flags). The agent ends each answer with a fenced ```` ```verdict ```` JSON block, which the normaliser extracts and validates against the ids in `case/case.json`.

**Memory layout the agent is told to use** (MASTER_PLAN §6): `/mnt/memory/case/suspects/<id>.md`, `case/evidence/<id>.md`, `case/theory.md`, `case/timeline.md`. The normaliser maps these paths to `entity` kinds, and the frontend maps entities to board objects. Changing the layout means changing the system prompt, the normaliser and the frontend together.

**Case data** (`case/`): `case.json` holds the fixed suspect and evidence ids, board positions, per-round doc lists and the `expected` verdicts per session. The round markdown files tag evidence with `[ev:<id>]`, and the normaliser regex-extracts those for `doc.loaded`. Planned storyline: S1 prime suspect Hale, S2 flips to Vance (Hale cleared), S3 flags the anonymous tip and the fake lab report as forgeries while the verdict holds.

**Fixture fallback:** `fixtures/demo.jsonl` is a hand-made contract-valid recording of all three sessions, generated from `case/` by `fixtures/make_fixture.py`. Front builds against it, and the backend replay falls back to it when no real recordings exist. If you change `case/` or the contract, regenerate it.

## Commands

All paths are relative to the repo root, and scripts run from there. See README.md for the full record → normalise → serve flow.

```bash
# Regenerate the dev fixture
python fixtures/make_fixture.py

# Frontend dev without a backend
python -m http.server 8080
# http://localhost:8080/frontend/index.html?source=fixture

# Backend
python3 -m venv backend/.venv && source backend/.venv/bin/activate
pip install -r backend/requirements.txt          # anthropic, fastapi, uvicorn[standard], python-dotenv
export ANTHROPIC_API_KEY=...                     # env only, never committed
python backend/setup_agent.py                    # writes backend/.ids.json
python backend/run_session.py 1                  # then 2, then 3, in order
python backend/normalize.py && python backend/check_contract.py
python backend/reset_memory.py                   # new memory store; do before every re-record
uvicorn backend.app:app --reload --port 8000
```

Frontend URL modes: `?source=fixture` (plays `/fixtures/demo.jsonl`), `?source=replay&speed=3` (SSE from `/api/replay`), `?source=live&session=N` (stretch). Use absolute fetch paths (`/case/case.json`, `/fixtures/demo.jsonl`, `/api/...`) so they work under both `http.server` and the backend. There is no test suite. `check_contract.py` validates the norm files and the fixture against the contract. Run it after every `normalize.py`.

## Gotchas

- Sessions must run in order 1→2→3 against the same memory store. Run `reset_memory.py` before re-recording so session 1 starts empty.
- Managed Agents and memory stores are beta. If a call shape differs from the plan, follow the starter repo (`github.com/rosscrooke/institutional-memory`) and the API error message.
- Raw tool-input shapes aren't guaranteed (`path`, `file_path`, `command`). The normaliser must read them defensively.
- Never commit `.env` or API keys. `.gitignore` covers `.env`, `.venv/` and `__pycache__/`.
- Per MASTER_PLAN §8: if something isn't working by T+45, cut it. The fixture is a valid fallback demo.
