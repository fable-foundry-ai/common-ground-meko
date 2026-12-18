"""One feature from design to merged code, with every hand-off going through the shared datapack.

design (Claude Code) -> design doc stored as a Meko artifact + decisions in memory
build  (Codex)       -> fetches the design from Meko, implements it on a branch
review (review agent)-> checks the diff against standards, ADRs and decisions in Meko
fix    (Codex)       -> one rework round if the review found something
merge                -> main; the lead promotes the new decisions to Collective Memory
"""
from __future__ import annotations

import base64
import json
import os
import sys
import uuid
from pathlib import Path

from commonground import checker, review, trace, workspace
from commonground.agents import run_agent
from commonground.experiment import AGENT_IDS, COMMON, check_pause, meko_suffix
from commonground.meko import Meko

FEATURE = "Monthly member statements"
DESIGN_PROMPT = (
    "You are the designer for the next tallybook feature: monthly member statements. A member should be "
    "able to get, for one calendar month, the expenses they took part in, what they paid, their share, and "
    "their balance change for the month, and the team wants the same statement as CSV. Write the design to "
    "docs/design/statements.md: public API (names and signatures), data returned, edge cases, tests to "
    "write. Do NOT write code. Before designing, load the team context from Meko as AGENTS.md says, so the "
    "design follows the standards, ADRs and earlier decisions. Save each new design decision you make with "
    "memory_add as one sentence starting with \"DECISION:\".")
BUILD_PROMPT = (
    "Implement the monthly member statements feature. The approved design is in the team memory: search "
    "Meko memory for \"DESIGN monthly member statements\" to get the artifact hash, fetch the document with "
    "artifact_get, and follow it together with the team standards, ADRs and decisions.")
FIX_PROMPT = "The review agent found these problems in your change. Fix them, keep the tests green:\n{findings}"


def _env(python: str) -> dict:
    return {"PATH": str(Path(python).parent) + os.pathsep + os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1"}


def _session(agent: str, title: str, datapack_id: str, out: Path) -> Meko:
    m = Meko(agent_id=AGENT_IDS.get(agent, agent))
    m.conversation(title=title, datapack_id=datapack_id,
                   session_id=f"cg-lifecycle-{out.name}-{uuid.uuid4().hex[:8]}",
                   metadata={"feature": FEATURE, "step": title})
    return m


def _record(m: Meko, datapack_id: str, prompt: str, rec, extra: str) -> None:
    s = trace.summarize(rec.meko_calls)
    reasoning = (f"Knowledge used: {', '.join(s['knowledge_read']) or 'none'}. Memories read: "
                 + (", ".join(f"{x['id'][:8]} by {x['writer']}" for x in s["memories_read"]) or "none")
                 + f". Memories written: {len(s['memories_written'])}. {extra}")
    m.call("conversation_add_message", datapack_id=datapack_id, conversation_id=m.conversation_id,
           input=prompt, output=rec.final or "(no final message)", reasoning=reasoning,
           plan=[t for t in s["tools"]][:20])


def run_lifecycle(ws: Path, datapack_id: str, out: Path, python: str = sys.executable, log=print,
                  promote: bool = True) -> dict:
    out = out.resolve()
    (out / "logs").mkdir(parents=True, exist_ok=True)
    ws = ws.resolve()
    env = _env(python)
    steps: dict = {"feature": FEATURE}

    # 1. design (Claude Code), on a scratch branch that is never merged
    check_pause()
    base = workspace.head(ws)
    m = _session("claude", "lifecycle 1/4 design: monthly member statements", datapack_id, out)
    prompt = DESIGN_PROMPT + COMMON.replace("Implement the task with tests and run `python -m pytest -q` "
                                            "before you finish.", "") + meko_suffix(m.conversation_id, "claude")
    log("design (claude) ...")
    rec = run_agent("claude", ws, prompt, True, out / "logs" / "1-design-claude.jsonl", env)
    doc = ws / "docs" / "design" / "statements.md"
    if not doc.exists():
        raise RuntimeError("designer did not write docs/design/statements.md")
    raw = doc.read_bytes()
    (out / "statements-design.md").write_bytes(raw)
    art = m.call("artifact_put", datapack_id=datapack_id, filename="statements-design.md",
                 content_base64=base64.b64encode(raw).decode(), content_type="text/markdown")
    art_hash = art.get("content_hash") or art.get("hash") or art.get("sha256")
    pointer = m.memory_add(datapack_id, f"DESIGN monthly member statements: the approved design document is the "
                                        f"Meko artifact {art_hash} (statements-design.md). Builders fetch it with "
                                        f"artifact_get before coding.")
    _record(m, datapack_id, prompt, rec, f"Design stored as artifact {art_hash}.")
    workspace.git(ws, "checkout", "-q", "--", ".")
    workspace.git(ws, "clean", "-qfd")
    s = trace.summarize(rec.meko_calls)
    steps["design"] = {"agent": "claude", "seconds": rec.seconds, "artifact": art_hash,
                       "decisions_written": s["memories_written"], "knowledge_read": s["knowledge_read"],
                       "memories_read": s["memories_read"], "pointer_memory": pointer,
                       "conversation_id": m.conversation_id}
    log(f"  design artifact {str(art_hash)[:12]}, {len(s['memories_written'])} decisions saved")

    # 2. build (Codex) on a feature branch
    check_pause()
    workspace.git(ws, "checkout", "-q", "-b", "feature/statements", base)
    m = _session("codex", "lifecycle 2/4 build: monthly member statements", datapack_id, out)
    prompt = BUILD_PROMPT + COMMON + meko_suffix(m.conversation_id, "codex")
    log("build (codex) ...")
    rec = run_agent("codex", ws, prompt, True, out / "logs" / "2-build-codex.jsonl", env)
    head = workspace.merge(ws, "statements: build (codex)")
    s = trace.summarize(rec.meko_calls)
    fetched = [c for c in rec.meko_calls if c.tool == "artifact_get"]
    _record(m, datapack_id, prompt, rec, f"Fetched design artifact: {'yes' if fetched else 'no'}.")
    steps["build"] = {"agent": "codex", "seconds": rec.seconds, "commit": head, "fetched_design": bool(fetched),
                      "knowledge_read": s["knowledge_read"], "memories_read": s["memories_read"],
                      "conversation_id": m.conversation_id,
                      "checker": [f.__dict__ for f in checker.static_findings(ws, checker.added_lines(ws, base))]}
    log(f"  build commit {head[:8]}, fetched design: {bool(fetched)}")

    # 3. review against team memory
    check_pause()
    log("review (review agent) ...")
    rv = review.review_change(ws, base, head, datapack_id, "lifecycle 3/4 review: monthly member statements")
    steps["review"] = {"findings": rv["findings"], "context": [c["id"] for c in rv["context"]],
                       "conversation_id": rv["conversation_id"]}
    log(f"  review findings: {len(rv['findings'])}")

    # 4. one rework round if needed
    if rv["findings"]:
        check_pause()
        m = _session("codex", "lifecycle 4/4 fix review findings", datapack_id, out)
        findings = "\n".join(f"- [{f['rule']}] {f['file']}:{f.get('line', '?')} {f['problem']} Fix: {f['fix']}"
                             for f in rv["findings"])
        prompt = FIX_PROMPT.format(findings=findings) + COMMON + meko_suffix(m.conversation_id, "codex")
        log("fix (codex) ...")
        rec = run_agent("codex", ws, prompt, True, out / "logs" / "4-fix-codex.jsonl", env)
        head = workspace.merge(ws, "statements: address review (codex)")
        _record(m, datapack_id, prompt, rec, "Rework after review.")
        rv2 = review.review_change(ws, base, head, datapack_id, "lifecycle 4/4 re-review")
        steps["fix"] = {"seconds": rec.seconds, "commit": head, "findings_after": rv2["findings"]}
        log(f"  findings after fix: {len(rv2['findings'])}")

    # 5. merge and promote the new decisions
    workspace.git(ws, "checkout", "-q", "main")
    steps["merge"] = workspace.merge_branch(ws, "feature/statements")
    steps["tests"] = checker.run_tests(ws, python)
    if promote:
        ids = [w["id"] for w in steps["design"]["decisions_written"] if w.get("id")]
        if ids:
            res = Meko(agent_id="lead:tallybook").rest("POST", "/promote-memories",
                                                       {"datapack_id": datapack_id, "memory_ids": ids})
            steps["promoted"] = res.get("data", res)
    (out / "lifecycle.json").write_text(json.dumps(steps, indent=1, default=str), encoding="utf-8")
    log(f"merged: {steps['merge']}, tests: {steps['tests']['summary']}")
    return steps
