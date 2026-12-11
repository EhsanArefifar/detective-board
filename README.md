# Case File: The Meridian Affair

A detective agent (Claude Managed Agents with a persistent memory store) works a fictional jewel theft over three sessions. Its memory is drawn live as a corkboard.

- Plan: `MASTER_PLAN.md` (shared spec and event contract)
- Back: `BACKEND_PLAN.md` (owns `backend/`)
- Front: `FRONTEND_PLAN.md` (owns `frontend/`)
- Case data: `case/` · Dev fixture: `fixtures/demo.jsonl` (regenerate with `python fixtures/make_fixture.py`)

Frontend dev without a backend (from the repo root):

    python -m http.server 8080
    # http://localhost:8080/frontend/index.html?source=fixture

Full app: see BACKEND_PLAN.md §7. Back finishes this README.
