"""Convert raw recordings into contract events (MASTER_PLAN.md §5). Offline: never calls the API.

Usage (from the repo root):  python backend/normalize.py
Reads  backend/recordings/raw/session{N}.jsonl + snapshot{N}.json
Writes backend/recordings/norm/session{N}.jsonl
"""
import json
import re
import sys

from common import CASE_DIR, EV_RE, NORM_DIR, RAW_DIR, load_case

MEM_ROOT = "/mnt/memory"
MEM_PATH_RE = re.compile(r"/mnt/memory/[^\s'\"<>|;&)]*")
VERDICT_RE = re.compile(r"```verdict\s*\n(.*?)```", re.DOTALL)
FRONT_MATTER_RE = re.compile(r"\A\s*---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)", re.DOTALL | re.MULTILINE)
SUSPICION_RE = re.compile(r"suspicion:\s*(\d+)")
STATUS_RE = re.compile(r"status:\s*(\w+)")
RELIABILITY_RE = re.compile(r"reliability:\s*(\w+)")

STATUSES = {"prime", "active", "cleared"}
RELIABILITIES = {"trusted", "disputed", "flagged"}
EFFECTS = {"implicates", "clears", "contradicts", "neutral"}

TEXT_CHUNK = 60
TEXT_STEP_MS = 50
PREVIEW_LEN = 140

_seen_unknown: set[str] = set()


def clamp(v) -> int:
    try:
        return max(0, min(100, int(round(float(v)))))
    except (TypeError, ValueError):
        return 0


STORE_DIR_RE = re.compile(r"^/mnt/memory/meridian-case-board[\w-]*")


def display(path: str) -> str:
    """Drop the store's mount folder so paths match the contract: /mnt/memory/case/x.md."""
    return STORE_DIR_RE.sub(MEM_ROOT, path)


def canon(path: str) -> str:
    """Comparable key for a memory file, whatever its prefix.

    The store is mounted at /mnt/memory/<store-name>/, while snapshots list store
    paths ('/case/x.md'). Both map to '/case/x.md'.
    """
    i = path.find("/case/")
    return path[i:] if i >= 0 else rel_mem(path)


def rel_mem(path: str) -> str:
    """Mount path → store path relative to /mnt/memory ('/case/x.md')."""
    return path[len(MEM_ROOT):] or "/" if path.startswith(MEM_ROOT) else path


def entity(path: str) -> dict:
    p = path.lower()
    m = re.search(r"case/(suspects|evidence)/([a-z0-9_-]+)\.md$", p)
    if m:
        return {"kind": "suspect" if m.group(1) == "suspects" else "evidence", "id": m.group(2)}
    if p.endswith("theory.md"):
        return {"kind": "theory", "id": None}
    if p.endswith("timeline.md"):
        return {"kind": "timeline", "id": None}
    return {"kind": "other", "id": None}


def parse_fields(text: str) -> dict:
    fields = {}
    if m := SUSPICION_RE.search(text):
        fields["suspicion"] = clamp(m.group(1))
    if (m := STATUS_RE.search(text)) and m.group(1).lower() in STATUSES:
        fields["status"] = m.group(1).lower()
    if (m := RELIABILITY_RE.search(text)) and m.group(1).lower() in RELIABILITIES:
        fields["reliability"] = m.group(1).lower()
    return fields


def make_preview(text: str) -> str:
    body = FRONT_MATTER_RE.sub("", text, count=1)
    return " ".join(body.split())[:PREVIEW_LEN]


def heredoc_body(command: str) -> str:
    """Best effort: the text between the first heredoc line and its terminator."""
    m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\s*(?:\n|$)", command, re.DOTALL)
    if m:
        return m.group(2)
    m = re.search(r"(?:echo|printf)\s+(['\"])(.*?)\1", command, re.DOTALL)
    return m.group(2).replace("\\n", "\n") if m else ""


def verdict_from(raw: dict, case: dict) -> dict | None:
    suspect_ids = {s["id"] for s in case["suspects"]}
    evidence_ids = {e["id"] for e in case["evidence"]}
    prime = str(raw.get("prime_suspect", "")).lower()
    if prime not in suspect_ids:
        print(f"  WARNING: verdict prime_suspect {prime!r} is not a case suspect")
        return None
    suspects = []
    for s in raw.get("suspects") or []:
        sid = str(s.get("id", "")).lower()
        if sid not in suspect_ids:
            continue
        status = str(s.get("status", "active")).lower()
        suspects.append({"id": sid, "suspicion": clamp(s.get("suspicion")),
                         "status": status if status in STATUSES else "active", "reason": str(s.get("reason", ""))})
    evidence = []
    for e in raw.get("evidence") or []:
        eid = str(e.get("id", "")).lower().removeprefix("ev:")
        if eid not in evidence_ids:
            continue
        rel = str(e.get("reliability", "trusted")).lower()
        eff = str(e.get("effect", "neutral")).lower()
        sus = str(e.get("suspect", "none")).lower()
        evidence.append({"id": eid, "reliability": rel if rel in RELIABILITIES else "disputed",
                         "effect": eff if eff in EFFECTS else "neutral",
                         "suspect": sus if sus in suspect_ids else "none"})
    flags = []
    for f in raw.get("flags") or []:
        eid = str(f.get("evidence", "")).lower().removeprefix("ev:")
        if eid in evidence_ids:
            flags.append({"evidence": eid, "reason": str(f.get("reason", ""))})
    return {
        "prime_suspect": prime,
        "confidence": clamp(raw.get("confidence")),
        "summary": str(raw.get("summary", "")),
        "changed": [str(c) for c in raw.get("changed") or []],
        "suspects": suspects,
        "evidence": evidence,
        "flags": flags,
    }


class Normalizer:
    def __init__(self, case: dict):
        self.case = case
        self.seq = 0

    def normalize(self, n: int, raw_lines: list[dict], snap: list[dict], prev_snap: list[dict] | None) -> list[dict]:
        self.out: list[dict] = []
        self.n = n
        self.last_t = 0
        self.known = {canon(f["path"]) for f in prev_snap or []}
        verdict_raw, idle_t = None, None

        for line in raw_lines:
            t = int(line.get("wall_ms", 0))
            if "meta" in line:
                self.start(line["meta"])
                continue
            ev = line.get("event") or {}
            typ = ev.get("type")
            if typ == "agent.tool_use":
                self.tool_use(t, ev)
            elif typ == "agent.message":
                text = "".join(b.get("text", "") for b in ev.get("content") or [] if b.get("type") == "text")
                found = VERDICT_RE.findall(text)
                if found:
                    verdict_raw = found[-1]
                self.text(t, VERDICT_RE.sub("", text).strip())
            elif typ == "session.status_idle":
                idle_t = t
            elif typ == "session.error":
                err = ev.get("error") or {}
                self.emit(t, "error", {"message": str(err.get("message") if isinstance(err, dict) else err)[:200]})
            elif typ not in _seen_unknown:
                _seen_unknown.add(typ)
                print(f"  (ignoring raw event type {typ})")

        end_t = max(idle_t if idle_t is not None else 0, self.last_t)
        if verdict_raw is None:
            print(f"  !!!!! WARNING: session {n} has no ```verdict block. Re-record this session. !!!!!")
        else:
            try:
                v = verdict_from(json.loads(verdict_raw), self.case)
            except json.JSONDecodeError as e:
                v = None
                print(f"  !!!!! WARNING: session {n} verdict JSON does not parse ({e}). Re-record. !!!!!")
            if v:
                self.emit(end_t, "verdict", v)
                print(f"  verdict: prime={v['prime_suspect']} confidence={v['confidence']} "
                      f"changed={len(v['changed'])} flags={[f['evidence'] for f in v['flags']]}")
        self.emit(end_t, "memory.snapshot", snapshot_data(snap, prev_snap))
        self.emit(end_t, "session.end", {"duration_ms": end_t})
        return self.out

    # --- emitters -------------------------------------------------------
    def emit(self, t: int, type_: str, data: dict):
        self.last_t = max(self.last_t, t)
        self.seq += 1
        self.out.append({"v": 1, "seq": self.seq, "session": self.n, "t": self.last_t, "type": type_, "data": data})

    def start(self, meta: dict):
        r = self.case["rounds"][str(self.n)]
        docs = meta.get("docs") or r["docs"]
        self.emit(0, "session.start", {"title": self.case["title"], "question": self.case["question"],
                                       "round_label": r["label"], "docs": docs})
        for i, name in enumerate(docs):
            path = CASE_DIR / f"round{self.n}" / name
            ids = EV_RE.findall(path.read_text()) if path.exists() else []
            self.emit(400 * i, "doc.loaded", {"name": name, "evidence_ids": list(dict.fromkeys(ids))})

    def text(self, t: int, text: str):
        for i in range(0, len(text), TEXT_CHUNK):
            self.emit(t + (i // TEXT_CHUNK) * TEXT_STEP_MS, "agent.text", {"text": text[i:i + TEXT_CHUNK]})

    def write(self, t: int, path: str, op: str, preview: str, fields: dict):
        key = canon(path)
        if op == "create" and key in self.known:
            op = "update"
        if op == "delete":
            self.known.discard(key)
        else:
            self.known.add(key)
        path = display(path)
        self.emit(t, "memory.write", {"path": path, "op": op, "entity": entity(path),
                                      "preview": preview, "fields": fields})

    def tool_use(self, t: int, ev: dict):
        name = (ev.get("name") or "").lower()
        inp = ev.get("input") or {}
        target = str(inp.get("file_path") or inp.get("path") or inp.get("pattern") or "")
        command = str(inp.get("command") or "")

        if name == "write" and target.startswith(MEM_ROOT):
            content = str(inp.get("content", ""))
            return self.write(t, target, "create", make_preview(content), parse_fields(content))
        if name == "edit" and target.startswith(MEM_ROOT):
            new = str(inp.get("new_string", ""))
            return self.write(t, target, "update", " ".join(new.split())[:PREVIEW_LEN], parse_fields(new))
        if name in ("read", "glob", "grep") and MEM_ROOT in target:
            m = MEM_PATH_RE.search(target)
            return self.emit(t, "memory.read", {"path": display(m.group(0) if m else target)})
        if name == "bash" and MEM_ROOT in command:
            if self.bash(t, command):
                return
        summary = command or target or json.dumps(inp)[:60]
        summary = STORE_DIR_RE.sub(MEM_ROOT, " ".join(summary.split()).replace("/mnt/memory/meridian-case-board/", "/mnt/memory/"))
        self.emit(t, "agent.tool", {"tool": name or "tool", "summary": summary[:60]})

    def bash(self, t: int, command: str) -> bool:
        paths = list(dict.fromkeys(p.rstrip("/.,") or MEM_ROOT for p in MEM_PATH_RE.findall(command)))
        if not paths:
            return False
        if re.search(r"(^|[;&|\s])rm\s", command):
            for p in paths:
                self.write(t, p, "delete", "", {})
            return True
        writes = re.search(r"(>{1,2}\s*['\"]?/mnt/memory|\btee\b|cat\s*<<|sed\s+-i)", command)
        if writes:
            # Target = the path right after a redirect/tee, else the last memory path.
            m = re.search(r"(?:>{1,2}|tee(?:\s+-a)?)\s*['\"]?(/mnt/memory/[^\s'\"<>|;&)]+)", command)
            target = m.group(1) if m else paths[-1]
            body = heredoc_body(command)
            op = "update" if re.search(r"sed\s+-i|>>|tee\s+-a", command) else "create"
            self.write(t, target, op, make_preview(body) if body else "", parse_fields(body or command))
            return True
        if re.search(r"\b(mkdir|touch)\b", command) and not re.search(r"\b(cat|ls|head|tail|find|grep)\b", command):
            return False
        for p in paths[:8]:
            self.emit(t, "memory.read", {"path": display(p)})
        return True


def snapshot_data(snap: list[dict], prev: list[dict] | None) -> dict:
    cur = {rel_mem(f["path"]): f["content"] for f in snap}
    old = {rel_mem(f["path"]): f["content"] for f in prev or []}
    return {
        "files": [{"path": p, "content": c} for p, c in sorted(cur.items())],
        "diff": {
            "added": sorted(p for p in cur if p not in old),
            "updated": sorted(p for p in cur if p in old and cur[p] != old[p]),
            "removed": sorted(p for p in old if p not in cur),
        },
    }


def load_snapshot(n: int) -> list[dict] | None:
    p = RAW_DIR / f"snapshot{n}.json"
    return json.loads(p.read_text()) if p.exists() else None


def main():
    case = load_case()
    norm = Normalizer(case)
    NORM_DIR.mkdir(parents=True, exist_ok=True)
    done = 0
    for n in (1, 2, 3):
        raw_path = RAW_DIR / f"session{n}.jsonl"
        if not raw_path.exists():
            print(f"session {n}: no raw recording, skipped")
            continue
        print(f"session {n}:")
        lines = [json.loads(l) for l in raw_path.read_text().splitlines() if l.strip()]
        snap = load_snapshot(n)
        if snap is None:
            print(f"  WARNING: snapshot{n}.json missing; memory.snapshot will be empty")
        events = norm.normalize(n, lines, snap or [], load_snapshot(n - 1) if n > 1 else None)
        out = NORM_DIR / f"session{n}.jsonl"
        out.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events))
        counts = {}
        for e in events:
            counts[e["type"]] = counts.get(e["type"], 0) + 1
        print(f"  {len(events)} events -> {out.relative_to(NORM_DIR.parent.parent.parent)}  {counts}")
        done += 1
    if not done:
        sys.exit("no raw recordings found in backend/recordings/raw/")


if __name__ == "__main__":
    main()
