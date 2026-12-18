"""The lead's view: memories waiting in Learnings, and promotion of team decisions to Collective Memory."""
from __future__ import annotations

from commonground.meko import Meko


def learnings(m: Meko, datapack_id: str) -> list[dict]:
    out, page = [], 1
    while True:
        res = m.rest("GET", f"/memories?datapack_id={datapack_id}&scope=learnings&page={page}&page_size=100")
        data = res.get("data", {})
        out += data.get("memories", [])
        if page >= (data.get("total_pages") or 1):
            return out
        page += 1


def is_decision(text: str) -> bool:
    return text.strip().upper().startswith(("DECISION", "DESIGN"))


def promote(m: Meko, datapack_id: str, memory_ids: list[str]) -> dict:
    if not memory_ids:
        return {"inserted_ids": [], "updated_ids": [], "not_found_ids": []}
    return m.rest("POST", "/promote-memories", {"datapack_id": datapack_id, "memory_ids": memory_ids}).get("data", {})
