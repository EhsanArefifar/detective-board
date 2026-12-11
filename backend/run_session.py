"""Run one real Managed Agents session and record its raw events.

Usage (from the repo root):  python backend/run_session.py 1   (then 2, then 3, in order)

Writes backend/recordings/raw/session{N}.jsonl and snapshot{N}.json.
"""
import json
import sys
import time

from common import RAW_DIR, client, load_case, load_ids, round_docs, snapshot_memory

MEMORY_INSTRUCTIONS = (
    "Your persistent case board. Reconcile against new documents and UPDATE entries; never duplicate."
)


def build_message(n: int, case: dict, docs: list[tuple[str, str]]) -> str:
    parts = [
        f"SESSION {n} of the Meridian case. New documents follow.",
        "1. First read your memory at /mnt/memory/ (if any).",
        "2. Read the new documents.",
        "3. Update memory following the protocol.",
        f"4. Answer: {case['question']}",
        "",
    ]
    for name, text in docs:
        parts += [f"=====  DOCUMENT: {name}  =====", text.strip(), ""]
    return "\n".join(parts)


def short(event) -> str:
    t = event.type
    if t == "agent.tool_use":
        inp = event.input or {}
        arg = inp.get("file_path") or inp.get("path") or inp.get("command") or inp.get("pattern") or ""
        return f"[tool] {event.name}: {str(arg)[:90]}"
    if t == "agent.message":
        text = "".join(getattr(b, "text", "") or "" for b in event.content)
        return f"[agent] {text[:120]!r}"
    if t == "session.status_idle":
        return f"[idle] {getattr(event.stop_reason, 'type', event.stop_reason)}"
    return f"[{t}]"


def dump(event) -> dict:
    try:
        return event.model_dump(mode="json")
    except Exception:
        return json.loads(event.to_json())


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("1", "2", "3"):
        raise SystemExit("usage: python backend/run_session.py <1|2|3>")
    n = int(sys.argv[1])
    ids, case = load_ids(), load_case()
    docs = round_docs(case, n)
    cl = client()

    session = cl.beta.sessions.create(
        agent=ids["agent_id"],
        environment_id=ids["environment_id"],
        title=f"Meridian S{n}",
        resources=[
            {
                "type": "memory_store",
                "memory_store_id": ids["memory_store_id"],
                "access": "read_write",
                "instructions": MEMORY_INSTRUCTIONS,
            }
        ],
    )
    print(f"session {n}: https://platform.claude.com/sessions/{session.id}")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = RAW_DIR / f"session{n}.jsonl"
    message = build_message(n, case, docs)
    t0 = time.time()
    with raw_path.open("w") as out:
        out.write(json.dumps({"wall_ms": 0, "meta": {"session": n, "docs": [d for d, _ in docs], "session_id": session.id}}) + "\n")
        with cl.beta.sessions.events.stream(session.id) as stream:
            cl.beta.sessions.events.send(
                session.id,
                events=[{"type": "user.message", "content": [{"type": "text", "text": message}]}],
            )
            for event in stream:
                out.write(json.dumps({"wall_ms": int((time.time() - t0) * 1000), "event": dump(event)}) + "\n")
                out.flush()
                print(f"{(time.time() - t0):6.1f}s {short(event)}")
                if event.type == "session.status_idle":
                    reason = getattr(event.stop_reason, "type", None)
                    if reason != "requires_action":
                        break
                if event.type == "session.status_terminated":
                    break
    print(f"raw events -> {raw_path}")

    snap = snapshot_memory(cl, ids["memory_store_id"])
    snap_path = RAW_DIR / f"snapshot{n}.json"
    snap_path.write_text(json.dumps(snap, indent=2) + "\n")
    print(f"memory snapshot ({len(snap)} files) -> {snap_path}")

    text = raw_path.read_text()
    if "```verdict" not in text:
        print("WARNING: no ```verdict block found in this session; re-record it.")
    print(f"session URL: https://platform.claude.com/sessions/{session.id}")


if __name__ == "__main__":
    main()
