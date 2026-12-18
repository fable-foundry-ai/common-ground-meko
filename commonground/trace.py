"""Turn an agent's Meko tool calls into a decision trace: what it read, what it wrote, and from whom."""
from __future__ import annotations

import re
from typing import Any, Iterable

from commonground.agents import MekoCall

DECISION_MARKERS = {
    "D1": [r";", r"\bcsv\b", r"delimiter"],
    "D2": [r"basis point", r"_bps\b"],
    "D3": [r"flags?\.enabled", r"feature flag", r"flags\.known"],
    "D4": [r"\bjoin\b.*add_member|add_member.*\bjoin\b|deprecat.*add_member"],
}
REQUIRED = {"D1": 2, "D2": 1, "D3": 1, "D4": 1}


def mentions(decision: str, text: str) -> bool:
    text = text.lower()
    hits = sum(1 for pat in DECISION_MARKERS[decision] if re.search(pat, text))
    return hits >= REQUIRED[decision]


def rule_label(chunk: str) -> str:
    m = re.search(r"\[(S\d|ADR-\d{3})\]", chunk) or re.search(r"(ADR-\d{3})", chunk)
    if m:
        return m.group(1)
    first = chunk.strip().splitlines()[0] if chunk.strip() else ""
    return first.split(">")[-1].removeprefix("Section:").strip()[:60]


def _items(result: Any) -> Iterable[tuple[str, dict]]:
    if not isinstance(result, dict):
        return
    res = result.get("results")
    if isinstance(res, dict):  # context_search buckets
        for kind, bucket in (("memory", res.get("memory")), ("knowledge", res.get("knowledge_base"))):
            for it in bucket or []:
                yield kind, it
    elif isinstance(res, list):
        for it in res:
            yield ("knowledge" if "chunk_text" in it else "memory"), it


def summarize(calls: list[MekoCall]) -> dict:
    """Retrieved memories and knowledge chunks, and memories written, de-duplicated."""
    read_mem: dict[str, dict] = {}
    read_kb: dict[str, str] = {}
    written: list[dict] = []
    for c in calls:
        if c.tool == "memory_add":
            before = len(written)
            for kind, it in _items(c.result):
                written.append({"id": it.get("id"), "text": it.get("memory", "")})
            if len(written) == before and c.args.get("text"):  # refused or failed: kept, with no id
                written.append({"id": None, "text": c.args["text"]})
            continue
        for kind, it in _items(c.result):
            if kind == "memory" and it.get("id"):
                read_mem[it["id"]] = {"id": it["id"], "text": it.get("memory", ""),
                                      "writer": it.get("agent_id"), "score": round(it.get("score") or 0, 3)}
            elif kind == "knowledge":
                read_kb[it.get("id", "")] = rule_label(it.get("chunk_text", ""))
    return {"tools": [c.tool for c in calls], "memories_read": list(read_mem.values()),
            "knowledge_read": sorted(set(read_kb.values())), "memories_written": written}


def decision_evidence(decision: str, summary: dict) -> dict:
    """Did this run read (or write) a memory carrying the decision? Who wrote it?"""
    read = [m for m in summary["memories_read"] if mentions(decision, m["text"])]
    wrote = [m for m in summary["memories_written"] if mentions(decision, m["text"])]
    return {"read": read, "wrote": wrote}
