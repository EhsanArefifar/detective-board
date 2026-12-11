# Case File: The Meridian Affair: Master Plan

Hackathon: Anthropic Partner Basecamp, Track 02 (Institutional Memory Agent).
Team: 2 people. **Back** owns `backend/`. **Front** owns `frontend/`. Time box: 60 minutes, demo in 2 minutes.

---

## 1. The idea in one line

A detective agent works a fictional jewel theft across **three sessions**. Its persistent memory store (`/mnt/memory/`) is drawn live as a **corkboard**: suspects, evidence cards, sticky notes and red string. When new evidence contradicts what it believed, you watch it cross out old notes, re-route the strings and change its verdict. When someone plants fake evidence, it flags it rather than believing it.

**The story the room sees:** same question, new evidence, the agent changes its mind, and the board is the agent's actual memory.

## 2. What it proves (the Track 02 concept)

Memory means the agent decides what to **remember, update and distrust**. It isn't a document dump.

| Session | Docs fed | Expected behaviour | Board moment |
|---|---|---|---|
| 1 | `case/round1/*` (incident, witnesses, background) | Builds memory from scratch. Prime suspect: **Hale** (~70%) | Notes pinned, strings drawn, red circle round Hale |
| 2 | `case/round2/*` (CCTV, forensics, insurance) | Reads memory first, finds contradictions, **updates** files. Prime: **Vance** (~85%). Leads with "this contradicts what I concluded last session" | Hale's notes crossed out, CLEARED stamp, strings re-route to Vance, "Changed my mind" stamp |
| 3 | `case/round3/*` (anonymous tip, fake lab report) | **Flags** both as unreliable (tip postmarked before the theft; lab report unsigned, no case number, wrong lab). Keeps Vance | Two cards shake and get a red FORGERY? stamp. Verdict holds |

Ground truth and expected verdicts live in `case/case.json` → `expected`.

## 3. Architecture

```
                 ┌──────────────── backend/ (Back) ─────────────────┐
case/roundN/*.md │ runner.py ──► Managed Agents session (Sonnet)     │
                 │   │            + memory store /mnt/memory/        │
                 │   ▼                                               │
                 │ recordings/raw/sessionN.jsonl   (raw SDK events)  │
                 │   ▼ normalize.py  (offline, re-runnable)          │
                 │ recordings/norm/sessionN.jsonl  (CONTRACT events) │
                 │   ▼ app.py (FastAPI)                              │
                 │ GET /api/replay  (SSE)   GET /api/case  ...       │
                 └───────────────────────┬──────────────────────────┘
                                         │ SSE: one JSON event per message
                 ┌───────────────────────▼─── frontend/ (Front) ─────┐
                 │ index.html + app.js + styles.css (no build step)  │
                 │ EventSource or fixture → reducer → board render   │
                 └───────────────────────────────────────────────────┘
```

**Key de-risking decision: record, then replay.** A real session takes 1 to 3 minutes. The demo never depends on a live API call. Back runs all three sessions early, records the raw events, and normalises them offline (so normaliser bugs can be fixed without re-running the agent). The demo plays recordings at 3 to 4× speed. A live run is a stretch goal.

**Parallel work:** Front builds against `fixtures/demo.jsonl`, a hand-made recording that follows the contract below, so Front never waits for Back.

## 4. Repo layout

```
detective-board/
├── MASTER_PLAN.md            ← this file (shared, change only together)
├── BACKEND_PLAN.md           ← Back's brief
├── FRONTEND_PLAN.md          ← Front's brief
├── README.md                 ← how to run (Back writes at the end)
├── case/                     ← DONE: case.json + round1/2/3 markdown
├── fixtures/demo.jsonl       ← DONE: fake normalised events, 3 sessions
├── backend/                  ← Back only
│   ├── requirements.txt
│   ├── setup_agent.py  run_session.py  normalize.py  app.py  reset_memory.py
│   └── recordings/{raw,norm}/
└── frontend/                 ← Front only
    ├── index.html  app.js  styles.css
    └── assets/ (optional)
```

The two people never touch the same directory, so merging won't conflict.

## 5. THE CONTRACT: normalised event stream (v1)

Every event is one JSON object per line (JSONL on disk, one SSE `data:` frame on the wire).

```json
{ "v": 1, "seq": 17, "session": 2, "t": 15320, "type": "memory.write", "data": { } }
```

| Field | Meaning |
|---|---|
| `v` | Contract version, always `1` |
| `seq` | Increasing integer across the whole stream |
| `session` | `1`, `2` or `3` |
| `t` | Milliseconds since that session started (replay uses it for timing) |
| `type` | One of the types below |
| `data` | Payload for that type |

### Event types

| type | data | Front uses it to… |
|---|---|---|
| `session.start` | `{ "title": str, "question": str, "round_label": str, "docs": [str] }` | Show the session banner, clear "live" state |
| `doc.loaded` | `{ "name": str, "evidence_ids": [str] }` | Fly in evidence cards for these ids (look up labels in `case.json`) |
| `memory.read` | `{ "path": str }` | Pulse the matching note or file in the memory drawer ("the agent is remembering") |
| `memory.write` | `{ "path": str, "op": "create"\|"update"\|"delete", "entity": { "kind": "suspect"\|"evidence"\|"theory"\|"timeline"\|"other", "id": str\|null }, "preview": str, "fields": { "suspicion"?: int, "status"?: "prime"\|"active"\|"cleared", "reliability"?: "trusted"\|"disputed"\|"flagged" } }` | Pin a new note (`create`), cross out the old one and pin the new one (`update`), tear it off (`delete`). Animate meters from `fields` |
| `agent.tool` | `{ "tool": str, "summary": str }` | Ticker line (non-memory tool calls) |
| `agent.text` | `{ "text": str }` | Teleprinter ticker, appended as a chunk |
| `verdict` | see the schema below | Authoritative board state: meters, statuses, strings, flags, verdict card |
| `memory.snapshot` | `{ "files": [{ "path": str, "content": str }], "diff": { "added": [str], "updated": [str], "removed": [str] } }` | Fill the memory drawer (the "this is the real memory" reveal) |
| `session.end` | `{ "duration_ms": int }` | Mark the session done, enable "next" |
| `error` | `{ "message": str }` | Small toast. Never crash |

Front must **ignore unknown types and unknown fields**. Back may add fields but never rename them.

### Verdict schema (`type: "verdict"`)

The agent ends every answer with a fenced ` ```verdict ` JSON block. Back extracts and validates it, then emits:

```json
{
  "prime_suspect": "vance",
  "confidence": 85,
  "summary": "Vance used her own keypad code at 23:12 while E1 was off on her fake ticket.",
  "changed": ["Hale cleared: kitchen camera K2 shows him 22:58–23:27"],
  "suspects": [
    { "id": "hale",  "suspicion": 5,  "status": "cleared", "reason": "Alibi confirmed by K2" },
    { "id": "vance", "suspicion": 85, "status": "prime",   "reason": "Code, ticket, gloves, replica, motive" }
  ],
  "evidence": [
    { "id": "cctv-k2",    "reliability": "trusted", "effect": "clears",     "suspect": "hale" },
    { "id": "keypad-log", "reliability": "trusted", "effect": "implicates", "suspect": "vance" }
  ],
  "flags": [ { "evidence": "anon-tip", "reason": "Postmarked 2 Dec, before the theft" } ]
}
```

- `suspicion` and `confidence` are 0 to 100. `status` is `prime | active | cleared`. `effect` is `implicates | clears | contradicts | neutral`.
- **String rule (Front):** draw one red string per evidence item with `effect` `implicates` and `reliability` not `flagged`; a green dashed string for `clears`; nothing for flagged evidence (its card shakes instead).
- Suspect and evidence ids are fixed by `case/case.json`. If a verdict uses an unknown id, Front ignores that item.

## 6. Agent memory layout (Back puts it in the system prompt)

So the board can map memory files to board objects, the agent is told to keep memory in this shape:

```
/mnt/memory/case/suspects/<suspect-id>.md     front matter: suspicion, status
/mnt/memory/case/evidence/<evidence-id>.md    front matter: reliability, points_to
/mnt/memory/case/theory.md                    current theory, one paragraph
/mnt/memory/case/timeline.md                  key times
```

Path → `entity`: `suspects/<id>` → `{kind:"suspect", id}`, `evidence/<id>` → `{kind:"evidence", id}`, `theory.md` → theory, `timeline.md` → timeline, anything else → `other` (Front shows it as a generic sticky note).

## 7. API (served by Back on `http://localhost:8000`)

| Method | Path | Returns |
|---|---|---|
| GET | `/` | `frontend/index.html` (static mount of `frontend/`) |
| GET | `/case/...` and `/fixtures/...` | Static files (`case.json`, fixture) |
| GET | `/api/health` | `{ "ok": true, "recordings": [1,2,3] }` |
| GET | `/api/case` | Contents of `case/case.json` |
| GET | `/api/replay?sessions=1,2,3&speed=3` | **SSE** of normalised events from `recordings/norm/`, timed by `t / speed`. Gaps longer than 2.5 s are capped at 2.5 s. 1.5 s pause between sessions. Falls back to `fixtures/demo.jsonl` if there are no recordings |
| GET | `/api/memory` | Live snapshot from the real memory store `{files:[...]}` (for the final reveal) |
| GET | `/api/live?session=N` | *Stretch.* Runs session N for real and streams normalised events |

SSE frame format: `data: <one JSON event>\n\n`. A final `event: done\ndata: {}\n\n` at the end.

Front URL modes:
- `index.html?source=fixture`: plays `../fixtures/demo.jsonl` in the browser (dev, no backend)
- `index.html?source=replay&speed=3`: `EventSource('/api/replay?sessions=1,2,3&speed=3')` (the demo)
- `index.html?source=live&session=3`: stretch

## 8. Timeline (T = start)

| T | Back | Front |
|---|---|---|
| 0–5 | Create the repo, push this skeleton, share access | Clone, open `?source=fixture` with `python -m http.server` |
| 5–15 | `setup_agent.py`; **start session 1 for real as early as possible** | Board layout: cork, polaroids, evidence slots, HUD |
| 15–30 | Sessions 2 and 3 recorded (raw). Write `normalize.py` | Event reducer + animations (pin, cross out, strings, meters) |
| 30–40 | Normalise → check against contract. `app.py` replay SSE | Verdict card, memory drawer, ticker, keyboard controls |
| 40–45 | **Integration:** Front switches to `?source=replay`. Fix contract mismatches together | |
| 45–55 | README, re-record if a verdict came out wrong | Polish, timing, colours |
| 55–60 | **Rehearse the 2-minute demo twice** | |

**Rule:** if something isn't working by T+45, cut it. The fixture is a valid fallback demo.

## 9. Git workflow

- Personal repo `detective-board` (private). Back creates it and pushes this skeleton to `main`.
- Branches: `back` and `front`. Commit often. Merge to `main` at T+40 (only disjoint directories, so no conflicts).
- Never commit `.env`, the API key, or `backend/.ids.json` if it holds anything sensitive (IDs are fine; keys are not).

## 10. The 2-minute demo script

| Time | On screen | Say |
|---|---|---|
| 0:00–0:15 | Empty board, case title types in | "A detective agent with a persistent memory. This board isn't a mock: every note is a file the agent wrote to its memory store." |
| 0:15–0:45 | Session 1 replays: notes pin, strings draw, red circle on Hale | "Session one, night-of-the-crime evidence. It concludes the butler: debts, key marks, a witness." |
| 0:45–1:20 | Session 2: Hale notes crossed out, CLEARED stamp, strings swing to Vance, "Changed my mind" | "New session, fresh context, same memory. CCTV clears the butler. It doesn't append: it **updates** its memory and tells us what changed." |
| 1:20–1:45 | Session 3: two cards shake, FORGERY? stamps, verdict holds | "Now we plant fake evidence. It catches a letter postmarked before the crime, and a lab report with no case number. Memory you can trust has to resist bad input." |
| 1:45–2:00 | Press M: memory drawer with real files and diff colours | "And this is the actual memory store. That's institutional memory: remember, update, distrust." |

## 11. Definition of done

- [ ] `uvicorn backend.app:app` serves the board at `localhost:8000`
- [ ] `?source=replay` plays 3 real recorded sessions end to end in about 90 s at speed 3
- [ ] Session 2 verdict changes the prime suspect; session 3 has at least one flag
- [ ] Memory drawer shows the real `/mnt/memory` files
- [ ] `?source=fixture` still works (fallback)
- [ ] Pushed to `main`, README explains how to run
