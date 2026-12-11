"""Validate normalised recordings and the fixture against the v1 event contract.

Usage (from the repo root):  python backend/check_contract.py
"""
import json
import sys

from common import FIXTURE, NORM_DIR, load_case

ENVELOPE = {"v", "seq", "session", "t", "type", "data"}
DATA_KEYS = {
    "session.start": {"title", "question", "round_label", "docs"},
    "doc.loaded": {"name", "evidence_ids"},
    "memory.read": {"path"},
    "memory.write": {"path", "op", "entity", "preview", "fields"},
    "agent.tool": {"tool", "summary"},
    "agent.text": {"text"},
    "verdict": {"prime_suspect", "confidence", "summary", "changed", "suspects", "evidence", "flags"},
    "memory.snapshot": {"files", "diff"},
    "session.end": {"duration_ms"},
    "error": {"message"},
}


def check_event(ev: dict, suspects: set) -> list[str]:
    errs = []
    if missing := ENVELOPE - ev.keys():
        return [f"missing envelope keys {sorted(missing)}"]
    if ev["v"] != 1:
        errs.append("v != 1")
    if ev["session"] not in (1, 2, 3):
        errs.append(f"bad session {ev['session']}")
    if not isinstance(ev["t"], int) or ev["t"] < 0:
        errs.append(f"bad t {ev['t']}")
    keys = DATA_KEYS.get(ev["type"])
    if keys is None:
        errs.append(f"unknown type {ev['type']}")
        return errs
    if missing := keys - ev["data"].keys():
        errs.append(f"{ev['type']} missing data keys {sorted(missing)}")
        return errs
    d = ev["data"]
    if ev["type"] == "memory.write":
        if d["op"] not in ("create", "update", "delete"):
            errs.append(f"bad op {d['op']}")
        if d["entity"].get("kind") not in ("suspect", "evidence", "theory", "timeline", "other"):
            errs.append(f"bad entity {d['entity']}")
    if ev["type"] == "verdict":
        if d["prime_suspect"] not in suspects:
            errs.append(f"unknown prime_suspect {d['prime_suspect']}")
        if not 0 <= d["confidence"] <= 100:
            errs.append("confidence out of range")
        for s in d["suspects"]:
            if s.get("status") not in ("prime", "active", "cleared"):
                errs.append(f"bad suspect status {s}")
    if ev["type"] == "memory.snapshot" and not {"added", "updated", "removed"} <= d["diff"].keys():
        errs.append("snapshot diff missing keys")
    return errs


def check_file(path, suspects: set, last_seq: int) -> tuple[int, int]:
    errors = 0
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        ev = json.loads(line)
        errs = check_event(ev, suspects)
        if isinstance(ev.get("seq"), int):
            if ev["seq"] <= last_seq:
                errs.append(f"seq {ev['seq']} not increasing")
            last_seq = ev["seq"]
        for e in errs:
            print(f"  {path.name}:{i}: {e}")
        errors += len(errs)
    return errors, last_seq


def main():
    suspects = {s["id"] for s in load_case()["suspects"]}
    total = 0
    files = [NORM_DIR / f"session{n}.jsonl" for n in (1, 2, 3) if (NORM_DIR / f"session{n}.jsonl").exists()]
    last = 0
    for p in files:
        errs, last = check_file(p, suspects, last)
        print(f"{p.name}: {'OK' if not errs else f'{errs} errors'}")
        total += errs
    errs, _ = check_file(FIXTURE, suspects, 0)
    print(f"{FIXTURE.name}: {'OK' if not errs else f'{errs} errors'}")
    total += errs
    if not files:
        print("(no normalised recordings yet)")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
