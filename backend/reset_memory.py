"""Point .ids.json at a fresh, empty memory store (run before every re-recording).

Usage (from the repo root):  python backend/reset_memory.py
"""
import time

from common import client, load_ids, save_ids


def main():
    ids = load_ids()
    cl = client()
    store = cl.beta.memory_stores.create(
        name=f"meridian-case-board-{int(time.time())}", description="Detective case board for MER-2026-001"
    )
    old = ids.get("memory_store_id")
    ids["memory_store_id"] = store.id
    save_ids(ids)
    print(f"memory store: {old} -> {store.id}")


if __name__ == "__main__":
    main()
