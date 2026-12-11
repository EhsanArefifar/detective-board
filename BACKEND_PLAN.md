# Backend Plan: Case File: The Meridian Affair

**Owner:** Back. **You own:** `backend/` (and `README.md` at the end). **Don't touch:** `frontend/`.
Read `MASTER_PLAN.md` §5 (event contract), §6 (memory layout) and §7 (API) first. They are the spec you must meet.

Base code: `github.com/rosscrooke/institutional-memory` (Track 02 starter). Reuse its patterns: `create_agent.py` (agent, environment and memory store), `run_session_2.py` (session with `resources=[memory_store]`, streaming events), `inspect_memory.py` (listing and retrieving memories).

---

## 0. Your goal in one sentence

Produce `backend/recordings/norm/session{1,2,3}.jsonl` from **real** agent runs, following the contract, and serve them over SSE from FastAPI together with the frontend.

**Priority order (cut from the bottom):**
1. Real session 1 running within 15 minutes (it takes minutes, so start early)
2. Raw recordings for sessions 1, 2 and 3
3. `normalize.py` → contract-valid JSONL
4. `app.py` with `/api/replay` SSE + static mounts
5. `/api/memory` live snapshot
6. *Stretch:* `/api/live`

## 1. Setup (3 min)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."     # hackathon team workspace key
```

`backend/requirements.txt`:
```
anthropic>=0.116.0
fastapi>=0.115
uvicorn[standard]>=0.30
python-dotenv>=1.0
```

All paths below are relative to the repo root. Run scripts from the repo root: `python backend/setup_agent.py`.

## 2. `backend/setup_agent.py`: agent, environment, memory store

Copy `create_agent.py` from the starter repo and change three things:
1. `name="Meridian Detective"`, keep `model="claude-sonnet-4-6"` and `tools=[{"type": "agent_toolset_20260401"}]`.
2. Replace the system prompt with **SYSTEM_PROMPT below** (verbatim).
3. Save all three IDs to one file, `backend/.ids.json`: `{"agent_id","environment_id","memory_store_id"}`.

~~~python
SYSTEM_PROMPT = """\
You are Inspector Moss's detective agent on case MER-2026-001, the theft of the
Meridian Diamond. You will work the case over several sessions. Each session you
receive new case documents. You must get sharper over time.

# Memory protocol (mandatory)

You have a persistent memory store at /mnt/memory/. It survives across
sessions. It is your case board.

1. At the START of every session, list /mnt/memory/ and read every file under
   /mnt/memory/case/ before reading the new documents.
2. Keep memory in exactly this layout (one file per entity, Markdown with YAML
   front matter):
   - /mnt/memory/case/suspects/<suspect-id>.md
       ---
       suspicion: <0-100>
       status: <prime|active|cleared>
       ---
       2-4 bullet points: what implicates or clears them, with evidence ids.
   - /mnt/memory/case/evidence/<evidence-id>.md
       ---
       reliability: <trusted|disputed|flagged>
       points_to: <suspect-id or none>
       ---
       One or two lines: what it shows and why you trust it or not.
   - /mnt/memory/case/theory.md   (your current theory, one short paragraph)
   - /mnt/memory/case/timeline.md (key times, one line each)
   Suspect ids: hale, vance, marchetti, reyes, okafor.
   Evidence ids: use the [ev:<id>] tags in the documents, without the "ev:" prefix.
   Only create evidence files for evidence that matters to your theory.
3. When new information CONTRADICTS memory, UPDATE the existing file (rewrite
   its front matter and bullets). Never keep two versions. Note the session
   number in the bullet ("S2: ...").
4. Do not blindly trust new documents. Check provenance, dates, signatures and
   consistency with evidence you already trust. If a document fails these
   checks, record it with reliability: flagged and explain why. Do not change
   your verdict because of flagged evidence.
5. Do not copy document text into memory. Record conclusions.
6. Write memory with simple file writes or edits, one file per call.

# How to answer

- If your view changed since the last session, LEAD with what changed and why,
  and say explicitly "this contradicts what I concluded last session".
- Be concise: at most 150 words of prose.
- END every answer with a fenced block tagged `verdict` containing ONLY JSON:

```verdict
{"prime_suspect":"<id>","confidence":<0-100>,"summary":"<one sentence>",
 "changed":["<short line>", ...],
 "suspects":[{"id":"<id>","suspicion":<0-100>,"status":"prime|active|cleared","reason":"<short>"}, ... all 5 ...],
 "evidence":[{"id":"<evidence-id>","reliability":"trusted|disputed|flagged","effect":"implicates|clears|contradicts|neutral","suspect":"<id or none>"}, ...],
 "flags":[{"evidence":"<evidence-id>","reason":"<short>"}]}
```
"""
~~~

Also write `backend/reset_memory.py`: create a **new** memory store and overwrite `memory_store_id` in `.ids.json`. Use it before every re-recording so session 1 starts from empty memory.

## 3. `backend/run_session.py N`: run and record a raw session

Based on `run_session_2.py`. Usage: `python backend/run_session.py 1` (then 2, then 3, **in order, same memory store**).

What it does:
1. Load ids from `backend/.ids.json`, the case from `case/case.json`, docs from `case/round{N}/*.md`, in the order listed in `case.json` → `rounds[N].docs`.
2. `session = client.beta.sessions.create(agent=..., environment_id=..., title=f"Meridian S{N}", resources=[{"type": "memory_store", "memory_store_id": ..., "access": "read_write", "instructions": "Your persistent case board. Reconcile against new documents and UPDATE entries; never duplicate."}])`
3. User message:
   ```
   SESSION {N} of the Meridian case. New documents follow.
   1. First read your memory at /mnt/memory/ (if any).
   2. Read the new documents.
   3. Update memory following the protocol.
   4. Answer: {case.question}

   =====  DOCUMENT: {name}  =====
   {text}
   ... (each doc)
   ```
4. Stream like the starter (`client.beta.sessions.events.stream(session.id)` + `events.send(...)` inside the `with`). For **every** event, append one line to `backend/recordings/raw/session{N}.jsonl`:
   ```python
   {"wall_ms": int((time.time() - t0) * 1000), "event": event.model_dump(mode="json")}
   ```
   Also print a short line to the console (like the starter) so you can see progress. Stop on `session.status_idle`.
5. Prepend a synthetic first line `{"wall_ms": 0, "meta": {"session": N, "docs": [...names], "session_id": session.id}}`.
6. After the stream ends, take a **memory snapshot** (code from `inspect_memory.py`: `client.beta.memory_stores.memories.list(store_id, path_prefix="/")`, then `retrieve(item.id, memory_store_id=store_id)` for each `item.type == "memory"`). Save it as `backend/recordings/raw/snapshot{N}.json` → `[{"path","content"}]`, sorted by path.
7. Print the session URL `https://platform.claude.com/sessions/{session.id}` for debugging.

**Start session 1 the moment this works.** While it runs, write the normaliser.

Sanity check after each run: did the agent end with a ` ```verdict ` block? Does it match `case.json → expected[N]`? If session 2 didn't switch to Vance or session 3 flagged nothing, tighten the prompt, run `reset_memory.py`, and re-record 1→2→3 (about 6 to 8 minutes total).

## 4. `backend/normalize.py`: raw → contract (offline, re-runnable)

Usage: `python backend/normalize.py` → writes `backend/recordings/norm/session{1,2,3}.jsonl`. It must never call the API.

Event mapping (raw `event["type"]` → contract):

| Raw | Emit |
|---|---|
| meta line | `session.start` with `title=case.title`, `question`, `round_label=case.rounds[N].label`, `docs`; then one `doc.loaded` per doc, with `evidence_ids` = regex `\[ev:([a-z0-9-]+)\]` over that doc's text (spread `t` 0, 400, 800 ms…) |
| `agent.tool_use` touching `/mnt/memory` | `memory.read` or `memory.write` (rules below) |
| `agent.tool_use` other | `agent.tool` `{tool: name, summary: first 60 chars of command/path}` |
| `agent.message` text blocks | Concatenate the text; **remove the ```verdict fence**; split the rest into ~60-char chunks → `agent.text`, spaced 50 ms apart starting at that event's `t` |
| Last verdict fence found | `verdict` (parsed JSON), emitted at the `session.status_idle` time |
| `session.status_idle` | after verdict: `memory.snapshot`, then `session.end` |
| anything else | ignore (but `print` unknown types once so you know what exists) |

**Tool input shapes are not guaranteed.** Read defensively, as the starter does: `inp.get("path") or inp.get("file_path") or inp.get("command") or ""`. Known toolset names: `bash`, `read`, `write`, `edit`, `glob`, `grep`. Print the first few raw tool_use events to confirm.

Memory op rules (`path` = first match of `/mnt/memory/[^\s'"<>|;]+`):
- `read`, `glob`, `grep`, or bash with `cat|ls|head|find` → `memory.read {path}`
- `write` → `create` if the path isn't in `known_paths`, else `update`. `preview` = the content body without front matter, first 140 chars. `fields` = parsed from the front matter in `content` (`suspicion`, `status`, `reliability`)
- `edit` → `update`. Parse `fields` from `new_string` with regex (`suspicion:\s*(\d+)`, `status:\s*(\w+)`, `reliability:\s*(\w+)`). `preview` = `new_string`, first 140 chars
- bash with `rm` → `delete`. Bash with `>`, `tee`, `cat <<` or `sed -i` → create/update as for `write` (best effort on preview)
- `known_paths` = paths in the previous session's snapshot ∪ paths already written this session
- `entity`: `.../case/suspects/<id>.md` → `{kind: "suspect", id}`; `.../case/evidence/<id>.md` → `{kind: "evidence", id}`; `theory.md` → `{kind: "theory", id: null}`; `timeline.md` → `{kind: "timeline", id: null}`; else `{kind: "other", id: null}`. Strip `.md`, lowercase.

`memory.snapshot` = `snapshot{N}.json` files with paths **relative to `/mnt/memory`** as stored, plus `diff` vs `snapshot{N-1}.json` (added, removed, and updated = same path with different content).

Timing: `t` = the raw `wall_ms` (session-relative). `seq` = running counter **across all three files** (session 1 starts at 1, session 2 continues). Add `"v": 1` to everything.

Verdict validation: ensure `prime_suspect` and every `suspects[].id` are in the case's suspect ids, clamp numbers to 0 to 100, drop evidence entries whose id isn't in `case.json`. If no verdict parses, print a loud warning (and re-record that session).

Self-check: write `backend/check_contract.py`, which loads every norm file and `fixtures/demo.jsonl` and asserts the envelope keys plus `data` keys per type. Run it after every normalisation.

## 5. `backend/app.py`: FastAPI

```python
app = FastAPI()
# API routes first, then static mounts:
app.mount("/case", StaticFiles(directory="case"), name="case")
app.mount("/fixtures", StaticFiles(directory="fixtures"), name="fixtures")
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
```

Run from the repo root: `uvicorn backend.app:app --reload --port 8000` (add an empty `backend/__init__.py`).

Routes (contract in `MASTER_PLAN.md` §7):
- `GET /api/health` → `{"ok": true, "recordings": [n for n in 1..3 if norm file exists]}`
- `GET /api/case` → `case/case.json`
- `GET /api/replay?sessions=1,2,3&speed=3` → `StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})`. Generator: for each session, load the norm file (fallback: filter `fixtures/demo.jsonl` by session). Sleep `min(dt, 2500) / speed / 1000` seconds between events (dt = difference in `t`), `await asyncio.sleep(1.5)` between sessions, yield `f"data: {json.dumps(ev)}\n\n"`, and finally `"event: done\ndata: {}\n\n"`. Use `async def` + `asyncio.sleep`.
- `GET /api/memory` → live snapshot of the current memory store (same code as step 3.6) → `{"files": [...]}`. On error → `{"files": [], "error": str}`.
- CORS: allow `*` (harmless, helps if Front runs another port).

## 6. Stretch: `/api/live?session=N`

Refactor the run and normalise steps into generator functions so the same mapping streams live: run the session in a thread, push raw events into a queue, normalise incrementally, and yield SSE. Only attempt this after T+45 if everything else is done.

## 7. Hand-off checklist (by T+40)

- [ ] `recordings/norm/session1..3.jsonl` exist and pass `check_contract.py`
- [ ] Session 1 prime = hale, session 2 prime = vance with a non-empty `changed`, session 3 has `flags` for `anon-tip` and/or `kessler-report`
- [ ] `curl -N "localhost:8000/api/replay?sessions=1&speed=10"` streams events
- [ ] `localhost:8000/` serves Front's `index.html`
- [ ] Tell Front: "replay is live, switch to `?source=replay&speed=3`"
- [ ] README: setup, record (`setup_agent` → `run_session 1/2/3` → `normalize`), serve, open URL

## 8. Gotchas

- Managed Agents and memory stores are beta. If a call shape differs from this plan, follow the **starter repo code** (it's the tested source) and the error message.
- `event.model_dump(mode="json")` should work on SDK pydantic models. If not, use `event.to_dict()` or `json.loads(event.to_json())`.
- Don't run sessions in parallel: they share one memory store and must run in order 1→2→3.
- Keep the API key in the env only. Add `.env`, `.venv/` and `__pycache__/` to `.gitignore`.
