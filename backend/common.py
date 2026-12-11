"""Shared paths and helpers for the backend scripts and the FastAPI app."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
CASE_DIR = ROOT / "case"
FIXTURE = ROOT / "fixtures" / "demo.jsonl"
IDS_FILE = BACKEND / ".ids.json"
RAW_DIR = BACKEND / "recordings" / "raw"
NORM_DIR = BACKEND / "recordings" / "norm"

EV_RE = re.compile(r"\[ev:([a-z0-9-]+)\]")

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    load_dotenv(BACKEND / ".env")
except ImportError:
    pass


def load_case() -> dict:
    return json.loads((CASE_DIR / "case.json").read_text())


def round_docs(case: dict, n: int) -> list[tuple[str, str]]:
    """[(name, text)] for round n, in the order case.json lists them."""
    return [(name, (CASE_DIR / f"round{n}" / name).read_text()) for name in case["rounds"][str(n)]["docs"]]


def load_ids() -> dict:
    if not IDS_FILE.exists():
        raise SystemExit(f"{IDS_FILE} not found: run `python backend/setup_agent.py` first")
    return json.loads(IDS_FILE.read_text())


def save_ids(ids: dict) -> None:
    IDS_FILE.write_text(json.dumps(ids, indent=2) + "\n")


def client():
    import anthropic

    return anthropic.Anthropic()


def snapshot_memory(cl, store_id: str) -> list[dict]:
    """Every memory in the store as [{"path", "content"}], sorted by path."""
    files = []
    for item in cl.beta.memory_stores.memories.list(store_id, path_prefix="/"):
        if getattr(item, "type", None) != "memory":
            continue
        content = getattr(item, "content", None)
        if content is None:
            content = cl.beta.memory_stores.memories.retrieve(item.id, memory_store_id=store_id).content
        files.append({"path": item.path, "content": content or ""})
    return sorted(files, key=lambda f: f["path"])
