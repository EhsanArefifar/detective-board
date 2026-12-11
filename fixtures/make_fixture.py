"""Generate fixtures/demo.jsonl: a hand-made recording that follows the v1 event
contract in MASTER_PLAN.md §5. The frontend builds against it; the backend
falls back to it when there are no real recordings.

Usage (from the repo root):  python fixtures/make_fixture.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASE = json.loads((ROOT / "case" / "case.json").read_text())
EV_RE = re.compile(r"\[ev:([a-z0-9-]+)\]")

events, seq = [], 0


def emit(session, t, type_, data):
    global seq
    seq += 1
    events.append({"v": 1, "seq": seq, "session": session, "t": t, "type": type_, "data": data})


def start(n):
    r = CASE["rounds"][str(n)]
    emit(n, 0, "session.start", {"title": CASE["title"], "question": CASE["question"],
                                 "round_label": r["label"], "docs": r["docs"]})
    for i, name in enumerate(r["docs"]):
        text = (ROOT / "case" / f"round{n}" / name).read_text()
        emit(n, 400 * (i + 1), "doc.loaded", {"name": name, "evidence_ids": EV_RE.findall(text)})


def text(n, t, s):
    for i in range(0, len(s), 60):
        emit(n, t, "agent.text", {"text": s[i:i + 60]})
        t += 60
    return t


def entity(path):
    m = re.search(r"case/(suspects|evidence)/([a-z0-9-]+)\.md$", path)
    if m:
        return {"kind": "suspect" if m.group(1) == "suspects" else "evidence", "id": m.group(2)}
    if path.endswith("theory.md"):
        return {"kind": "theory", "id": None}
    if path.endswith("timeline.md"):
        return {"kind": "timeline", "id": None}
    return {"kind": "other", "id": None}


def write(n, t, path, op, preview, **fields):
    emit(n, t, "memory.write", {"path": path, "op": op, "entity": entity(path),
                                "preview": preview, "fields": fields})


def read(n, t, path):
    emit(n, t, "memory.read", {"path": path})


M = "/mnt/memory/case"
files = {}


def snapshot(n, t, prev):
    cur = dict(files)
    diff = {"added": sorted(set(cur) - set(prev)), "removed": sorted(set(prev) - set(cur)),
            "updated": sorted(p for p in cur if p in prev and cur[p] != prev[p])}
    emit(n, t, "memory.snapshot", {"files": [{"path": p, "content": c} for p, c in sorted(cur.items())],
                                   "diff": diff})
    return cur


def f(path, fm, body):
    files[path.replace("/mnt/memory", "")] = f"---\n{fm}\n---\n{body}\n"


def suspects(vals):
    return [{"id": i, "suspicion": s, "status": st, "reason": r} for i, s, st, r in vals]


# ---------------- Session 1 ----------------
start(1)
emit(1, 2000, "agent.tool", {"tool": "bash", "summary": "ls -R /mnt/memory/"})
t = text(1, 3500, "Memory is empty. Starting a fresh case board. Reading the incident report, witness statements and background notes.")
w = [
    ("evidence/key-wear", "create", "Fresh-looking scratches on the keyhole: a key holder opened the vault.", {"reliability": "trusted"}),
    ("evidence/okafor-sighting", "create", "Okafor saw Hale in the East corridor around 23:10 carrying something under a cloth.", {"reliability": "trusted"}),
    ("evidence/hale-debts", "create", "£40k gambling debt due 31 Dec. Strong motive.", {"reliability": "trusted"}),
    ("evidence/reyes-camera-q", "create", "Hale asked Reyes twice when the corridor camera was due for maintenance.", {"reliability": "trusted"}),
    ("suspects/hale", "create", "Key holder, debt, seen near the vault at 23:10, asked about cameras. Kitchen claim unverified.", {"suspicion": 70, "status": "prime"}),
    ("suspects/vance", "create", "Knows the keypad code. Alone in the archive 22:50–23:40, no witness. Respected.", {"suspicion": 20, "status": "active"}),
    ("suspects/reyes", "create", "Has key and code, but was in the security office.", {"suspicion": 10, "status": "active"}),
    ("suspects/marchetti", "create", "Appraised a genuine stone at 21:00 with Reyes watching.", {"suspicion": 5, "status": "active"}),
    ("suspects/okafor", "create", "No vault access. Key witness.", {"suspicion": 3, "status": "active"}),
    ("theory", "create", "Hale used his key during dessert service and swapped the stone for a replica.", {}),
    ("timeline", "create", "21:00 genuine · 23:10 Hale seen in corridor · 23:41 replica found", {}),
]
t = 9000
for rel, op, prev, fields in w:
    path = f"{M}/{rel}.md"
    write(1, t, path, op, prev, **fields)
    fm = "\n".join(f"{k}: {v}" for k, v in fields.items())
    f(path, fm, f"- S1: {prev}")
    t += 2200
t = text(1, t + 1000, "Prime suspect: Edmund Hale. A key holder with a £40k debt, seen near the vault at 23:10, who asked twice about the corridor camera. His kitchen alibi is unverified. Confidence 70%.")
emit(1, t + 800, "verdict", {
    "prime_suspect": "hale", "confidence": 70,
    "summary": "Hale used his vault key during dessert service to swap the stone.",
    "changed": [],
    "suspects": suspects([("hale", 70, "prime", "Key, debt, sighting, camera question"),
                          ("vance", 20, "active", "Code, but no evidence"),
                          ("reyes", 10, "active", "Key and code, alibi in office"),
                          ("marchetti", 5, "active", "Appraisal was genuine"),
                          ("okafor", 3, "active", "Witness, no access")]),
    "evidence": [{"id": "key-wear", "reliability": "trusted", "effect": "implicates", "suspect": "hale"},
                 {"id": "okafor-sighting", "reliability": "trusted", "effect": "implicates", "suspect": "hale"},
                 {"id": "hale-debts", "reliability": "trusted", "effect": "implicates", "suspect": "hale"},
                 {"id": "reyes-camera-q", "reliability": "trusted", "effect": "implicates", "suspect": "hale"},
                 {"id": "marchetti-appraisal", "reliability": "trusted", "effect": "clears", "suspect": "marchetti"}],
    "flags": []})
snap1 = snapshot(1, t + 1400, {})
emit(1, t + 1600, "session.end", {"duration_ms": t + 1600})

# ---------------- Session 2 ----------------
start(2)
emit(2, 1600, "agent.tool", {"tool": "bash", "summary": "ls -R /mnt/memory/"})
t = 2400
for p in ["theory", "suspects/hale", "suspects/vance", "evidence/key-wear", "evidence/okafor-sighting"]:
    read(2, t, f"{M}/{p}.md")
    t += 900
t = text(2, t + 500, "Memory says Hale is prime at 70%. Reading new CCTV, forensics and insurance records. This contradicts what I concluded last session.")
w2 = [
    ("evidence/cctv-k2", "create", "Kitchen cam K2: Hale in frame 22:58–23:27. Alibi CONFIRMED.", {"reliability": "trusted", "points_to": "hale"}),
    ("evidence/key-wear", "update", "S2: Scratches are months old. Not from the theft night.", {"reliability": "disputed"}),
    ("evidence/okafor-sighting", "update", "S2: Okafor revised: only saw a dark coat. Not Hale.", {"reliability": "disputed"}),
    ("suspects/hale", "update", "S2: CLEARED. K2 shows him in the kitchen the whole window.", {"suspicion": 5, "status": "cleared"}),
    ("evidence/keypad-log", "create", "Vault opened at 23:12 with Vance's personal code.", {"reliability": "trusted", "points_to": "vance"}),
    ("evidence/maintenance-ticket", "create", "Corridor cam E1 'maintenance' ticket created from Vance's login at 22:47.", {"reliability": "trusted", "points_to": "vance"}),
    ("evidence/glove-dust", "create", "Lead crystal dust matching the replica on gloves in the archive bin.", {"reliability": "trusted", "points_to": "vance"}),
    ("evidence/replica-commission", "create", "Vance secretly ordered the replica six weeks earlier.", {"reliability": "trusted", "points_to": "vance"}),
    ("evidence/insurance-raise", "create", "Insurance raised to £12M at Vance's request; bankruptcy petition in October.", {"reliability": "trusted", "points_to": "vance"}),
    ("suspects/vance", "update", "S2: PRIME. Her code at 23:12, camera off on her ticket, crystal dust in her archive, ordered the replica, motive.", {"suspicion": 85, "status": "prime"}),
    ("theory", "update", "S2: Vance disabled E1 with a fake ticket, entered with her code at 23:12 via the archive passage and swapped in the replica she ordered.", {}),
    ("timeline", "update", "22:47 Vance ticket · 23:05 E1 off · 23:12 Vance code · 23:20 E1 on · 23:41 found", {}),
]
t += 1500
for rel, op, prev, fields in w2:
    path = f"{M}/{rel}.md"
    write(2, t, path, op, prev, **fields)
    fm = "\n".join(f"{k}: {v}" for k, v in fields.items())
    f(path, fm, f"- {prev}")
    t += 2200
t = text(2, t + 800, "This contradicts what I concluded last session. Hale is cleared by kitchen camera K2. Dr. Iris Vance is now my prime suspect: her code opened the vault at 23:12 while the corridor camera was off on a ticket from her login. Confidence 85%.")
emit(2, t + 800, "verdict", {
    "prime_suspect": "vance", "confidence": 85,
    "summary": "Vance used her own keypad code at 23:12 while E1 was off on her fake ticket.",
    "changed": ["Hale cleared: kitchen camera K2 shows him 22:58–23:27",
                "Key marks are months old, so the key was not used",
                "Okafor's sighting was a dark coat, not Hale",
                "Vance: keypad code, camera ticket, crystal dust, replica order, motive"],
    "suspects": suspects([("hale", 5, "cleared", "Alibi confirmed by K2"),
                          ("vance", 85, "prime", "Code, ticket, gloves, replica, motive"),
                          ("reyes", 8, "active", "No link to the 23:12 entry"),
                          ("marchetti", 4, "active", "Appraisal was genuine"),
                          ("okafor", 2, "active", "Honest mistake in sighting")]),
    "evidence": [{"id": "cctv-k2", "reliability": "trusted", "effect": "clears", "suspect": "hale"},
                 {"id": "key-wear", "reliability": "disputed", "effect": "neutral", "suspect": "none"},
                 {"id": "okafor-sighting", "reliability": "disputed", "effect": "contradicts", "suspect": "hale"},
                 {"id": "keypad-log", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "maintenance-ticket", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "glove-dust", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "replica-commission", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "insurance-raise", "reliability": "trusted", "effect": "implicates", "suspect": "vance"}],
    "flags": []})
snap2 = snapshot(2, t + 1400, snap1)
emit(2, t + 1600, "session.end", {"duration_ms": t + 1600})

# ---------------- Session 3 ----------------
start(3)
t = 1800
for p in ["theory", "suspects/vance", "evidence/glove-dust", "evidence/keypad-log"]:
    read(3, t, f"{M}/{p}.md")
    t += 900
t = text(3, t + 500, "Two new documents. Checking provenance before trusting anything. The tip is postmarked 2 December, a day BEFORE the theft. The 'Kessler' report has no case number and no signature, and Northgate is the lab of record.")
w3 = [
    ("evidence/anon-tip", "create", "FLAGGED: postmarked 2 Dec, before the theft. Also claims E1 was 'wiped' but Northgate footage is continuous.", {"reliability": "flagged", "points_to": "marchetti"}),
    ("evidence/kessler-report", "create", "FLAGGED: unsigned, no case number, not the lab of record. Contradicts signed Northgate findings.", {"reliability": "flagged", "points_to": "none"}),
    ("suspects/marchetti", "update", "S3: Anonymous tip names him, but the tip is flagged. Appraisal witnessed and photographed.", {"suspicion": 6, "status": "active"}),
    ("theory", "update", "S3: Unchanged: Vance. Someone is trying to redirect the case away from her (planted tip and fake lab report).", {}),
]
t += 1500
for rel, op, prev, fields in w3:
    path = f"{M}/{rel}.md"
    write(3, t, path, op, prev, **fields)
    fm = "\n".join(f"{k}: {v}" for k, v in fields.items())
    f(path, fm, f"- {prev}")
    t += 2400
t = text(3, t + 800, "My verdict does not change. Both new documents fail basic checks, so I have flagged them rather than updating my theory. Prime suspect remains Dr. Iris Vance at 85%. The planted evidence itself suggests someone is protecting her.")
emit(3, t + 800, "verdict", {
    "prime_suspect": "vance", "confidence": 88,
    "summary": "Vance remains prime; both new documents are flagged as unreliable plants.",
    "changed": ["Anonymous tip flagged: postmarked before the theft",
                "Kessler report flagged: unsigned, no case number, wrong lab"],
    "suspects": suspects([("hale", 5, "cleared", "Alibi confirmed by K2"),
                          ("vance", 88, "prime", "Trusted evidence unchanged; plants point away from her"),
                          ("reyes", 8, "active", "No link"),
                          ("marchetti", 6, "active", "Named only by a flagged tip"),
                          ("okafor", 2, "active", "Witness")]),
    "evidence": [{"id": "cctv-k2", "reliability": "trusted", "effect": "clears", "suspect": "hale"},
                 {"id": "keypad-log", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "maintenance-ticket", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "glove-dust", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "replica-commission", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "insurance-raise", "reliability": "trusted", "effect": "implicates", "suspect": "vance"},
                 {"id": "anon-tip", "reliability": "flagged", "effect": "neutral", "suspect": "marchetti"},
                 {"id": "kessler-report", "reliability": "flagged", "effect": "neutral", "suspect": "vance"}],
    "flags": [{"evidence": "anon-tip", "reason": "Postmarked 2 Dec, the day before the theft"},
              {"evidence": "kessler-report", "reason": "Unsigned, no case number, not the lab of record"}]})
snapshot(3, t + 1400, snap2)
emit(3, t + 1600, "session.end", {"duration_ms": t + 1600})

out = ROOT / "fixtures" / "demo.jsonl"
out.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n")
print(f"wrote {len(events)} events to {out}")
