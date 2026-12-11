# Case File: The Meridian Affair

A detective agent (Claude Managed Agents with a persistent memory store) works a fictional jewel theft over three sessions. Its memory is drawn live as a corkboard.

- Plan: `MASTER_PLAN.md` (shared spec and event contract)
- Back: `BACKEND_PLAN.md` (owns `backend/`)
- Front: `FRONTEND_PLAN.md` (owns `frontend/`)
- Case data: `case/` · Dev fixture: `fixtures/demo.jsonl` (regenerate with `python fixtures/make_fixture.py`)

Frontend dev without a backend (from the repo root):

    python -m http.server 8080
    # http://localhost:8080/frontend/index.html?source=fixture

## Backend

Run everything from the repo root.

**Setup**

    python3 -m venv backend/.venv && source backend/.venv/bin/activate
    pip install -r backend/requirements.txt
    export ANTHROPIC_API_KEY=...        # or put it in .env (git-ignored)

**Record** (real agent runs: 1 to 3 minutes each, strictly in order 1 → 2 → 3)

    python backend/setup_agent.py       # once: agent, environment, memory store -> backend/.ids.json
    python backend/run_session.py 1     # -> recordings/raw/session1.jsonl + snapshot1.json
    python backend/run_session.py 2
    python backend/run_session.py 3
    python backend/normalize.py         # raw -> recordings/norm/session{1,2,3}.jsonl (offline)
    python backend/check_contract.py    # validates norm files and the fixture

Check the verdict line that `normalize.py` prints for each session against `case/case.json` → `expected`: S1 prime suspect hale, S2 vance with `changed` lines, S3 flags `anon-tip` and/or `kessler-report`. To re-record, run `python backend/reset_memory.py` (new empty memory store) and then sessions 1 → 2 → 3 again.

**Serve**

    uvicorn backend.app:app --reload --port 8000
    # http://localhost:8000/?source=replay&speed=3   (the demo)
    # http://localhost:8000/?source=fixture          (fallback)

`/api/replay` plays `backend/recordings/norm/`. Any session without a recording falls back to its slice of `fixtures/demo.jsonl`. Other routes: `/api/health`, `/api/case`, `/api/memory` (live snapshot of the memory store).
