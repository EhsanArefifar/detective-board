"""FastAPI server: SSE replay of normalised recordings plus static frontend, case and fixtures.

Run from the repo root:  uvicorn backend.app:app --reload --port 8000
"""
import asyncio
import json

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .common import CASE_DIR, FIXTURE, NORM_DIR, ROOT, client, load_case, load_ids, snapshot_memory

MAX_GAP_MS = 2500
SESSION_PAUSE_S = 1.5

app = FastAPI(title="Case File: The Meridian Affair")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def recorded_sessions() -> list[int]:
    return [n for n in (1, 2, 3) if (NORM_DIR / f"session{n}.jsonl").exists()]


def read_jsonl(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def session_events(n: int) -> list[dict]:
    """Recorded events for session n, or that session's slice of the fixture."""
    path = NORM_DIR / f"session{n}.jsonl"
    if path.exists():
        return read_jsonl(path)
    return [ev for ev in read_jsonl(FIXTURE) if ev.get("session") == n]


def parse_sessions(raw: str) -> list[int]:
    out = []
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit() and int(part) in (1, 2, 3) and int(part) not in out:
            out.append(int(part))
    return out or [1, 2, 3]


@app.get("/api/health")
def health():
    return {"ok": True, "recordings": recorded_sessions()}


@app.get("/api/case")
def get_case():
    return load_case()


@app.get("/api/replay")
async def replay(sessions: str = "1,2,3", speed: float = Query(3.0, gt=0, le=100)):
    order = parse_sessions(sessions)

    async def gen():
        for i, n in enumerate(order):
            if i:
                await asyncio.sleep(SESSION_PAUSE_S)
            prev_t = None
            for ev in session_events(n):
                t = ev.get("t", 0)
                if prev_t is not None:
                    dt = max(0, min(t - prev_t, MAX_GAP_MS))
                    if dt:
                        await asyncio.sleep(dt / speed / 1000)
                prev_t = t
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(
        gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@app.get("/api/memory")
def memory():
    try:
        store_id = load_ids()["memory_store_id"]
        return {"files": snapshot_memory(client(), store_id)}
    except BaseException as e:  # load_ids raises SystemExit when .ids.json is missing
        if isinstance(e, KeyboardInterrupt):
            raise
        return JSONResponse({"files": [], "error": str(e)})


# Static mounts go last so the /api routes win.
app.mount("/case", StaticFiles(directory=CASE_DIR), name="case")
app.mount("/fixtures", StaticFiles(directory=ROOT / "fixtures"), name="fixtures")
# index.html loads its assets as /frontend/..., which is how they resolve under `python -m http.server`.
app.mount("/frontend", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend-assets")
app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")
