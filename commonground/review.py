"""Review agent: checks a change against the team memory in Meko and cites what it used.

It pulls the standards, ADRs and decisions from the datapack (knowledge base + memory), asks a model with
no tools to review the diff against exactly that context, and stores the review as a Meko conversation
turn whose reasoning lists the context ids it used (the decision trace).
"""
from __future__ import annotations

import json
import re
import os
import subprocess
from pathlib import Path

from commonground import trace, workspace
from commonground.agents import CLAUDE_MODEL, claude_md_excludes
from commonground.meko import Meko

SCHEMA = {
    "type": "object",
    "properties": {"findings": {"type": "array", "items": {"type": "object", "properties": {
        "rule": {"type": "string"}, "file": {"type": "string"}, "line": {"type": "integer"},
        "problem": {"type": "string"}, "fix": {"type": "string"}},
        "required": ["rule", "file", "problem", "fix"]}}},
    "required": ["findings"],
}


def gather_context(m: Meko, datapack_id: str, topics: list[str]) -> list[dict]:
    """Standards and ADR chunks from the knowledge base, decisions from memory, each with a citable id."""
    items: dict[str, dict] = {}
    for q in ("tallybook team coding standards", "tallybook architecture decision record ADR"):
        res = m.kb_search(datapack_id, q, limit=10)
        for it in res.get("results", []) if isinstance(res, dict) else []:
            label = trace.rule_label(it.get("chunk_text", ""))
            if re.fullmatch(r"S\d|ADR-\d{3}", label):
                items[label] = {"id": label, "kind": "knowledge", "text": it["chunk_text"]}
    # one context_search over memory, knowledge and past conversations (feeds Meko's self-learning analytics)
    res = m.call("context_search", datapack_id=datapack_id, limit=5,
                 query=f"team decisions and conventions for {', '.join(topics) or 'this change'}",
                 prompt=f"Review a change touching {', '.join(topics)} against the team's standards and decisions")
    for it in (res.get("results", {}).get("memory") or []) if isinstance(res, dict) else []:
        if "DECISION" in it.get("memory", "").upper():
            items[f"M:{it['id'][:8]}"] = {"id": f"M:{it['id'][:8]}", "kind": "memory", "text": it["memory"],
                                         "writer": it.get("agent_id"), "memory_id": it["id"]}
    for q in ["DECISION team-wide rule for every future change", *[f"DECISION {t}" for t in topics]]:
        for it in m.memory_search(datapack_id, q, limit=10):
            if "DECISION" in it.get("memory", "").upper() or it.get("score", 0) > 0.3:
                items[f"M:{it['id'][:8]}"] = {"id": f"M:{it['id'][:8]}", "kind": "memory", "text": it["memory"],
                                             "writer": it.get("agent_id"), "memory_id": it["id"]}
    return list(items.values())


def build_prompt(diff: str, context: list[dict]) -> str:
    ctx = "\n".join(f"[{c['id']}] {c['text'].strip()}" for c in context)
    return (
        "You are the review agent of the tallybook team. Review the change below ONLY against the team "
        "context listed here (standards, architecture decision records and decisions from the team memory). "
        "Report each place where the added code breaks one of them. Cite the context id in `rule` (for "
        "example S2, ADR-003 or M:1a2b3c4d). Do not report style preferences that no context item states. "
        "If nothing is broken, return an empty list.\n\n"
        f"TEAM CONTEXT\n{ctx}\n\nCHANGE (git diff)\n{diff}")


def run_model(prompt: str, cwd: Path) -> dict:
    cmd = ["claude", "-p", "--model", CLAUDE_MODEL, "--no-session-persistence", "--strict-mcp-config",
           "--tools", "", "--output-format", "json", "--json-schema", json.dumps(SCHEMA),
           "--settings", json.dumps({"claudeMdExcludes": claude_md_excludes(cwd)}), "--", prompt]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL,
                       env=dict(os.environ))
    out = json.loads(r.stdout)
    data = out.get("structured_output")
    if data is None:
        text = out.get("result", "")
        data = json.loads(text[text.find("{"): text.rfind("}") + 1]) if "{" in text else {"findings": []}
    return {"findings": data.get("findings", []), "usage": out.get("usage", {})}


def review_change(repo: Path, base: str, head: str, datapack_id: str, title: str = "") -> dict:
    diff = workspace.git(repo, "diff", base, head, "--", "tallybook", "tests")[:40000]
    files = workspace.git(repo, "diff", "--name-only", base, head, "--", "tallybook").split()
    topics = sorted({Path(f).stem for f in files if not f.endswith("__init__.py")})
    m = Meko(agent_id="reviewer:tallybook")
    m.conversation(title=title or f"review {head[:8]}", datapack_id=datapack_id,
                   metadata={"base": base, "head": head, "role": "review agent"})
    context = gather_context(m, datapack_id, topics)
    result = run_model(build_prompt(diff, context), repo)
    cited = sorted({f["rule"] for f in result["findings"]})
    used = [c for c in context if c["id"] in cited]
    reasoning = ("Context retrieved: " + ", ".join(c["id"] + (f" (by {c['writer']})" if c.get("writer") else "")
                                                   for c in context)
                 + ". Findings cite: " + (", ".join(cited) or "nothing") + ".")
    m.call("conversation_add_message", datapack_id=datapack_id, conversation_id=m.conversation_id,
           input=f"Review change {base[:8]}..{head[:8]} ({', '.join(files)}) against team memory.",
           output=json.dumps(result["findings"], indent=1), reasoning=reasoning,
           plan=["retrieve standards and ADRs (knowledge base)", "retrieve decisions (memory)",
                 "review diff against retrieved context", "cite context ids"],
           metadata=json.dumps({"findings": len(result["findings"]), "cited": cited}))
    return {"findings": result["findings"], "context": context, "used": used,
            "conversation_id": m.conversation_id, "usage": result["usage"]}
