"""Run the scripted sprint for one condition and one agent order, and record everything."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

from commonground import checker, trace, workspace
from commonground.agents import run_agent
from commonground.meko import Meko, MekoError
from commonground.tasks import COMMON, SPRINT, Task, agent_for

AGENT_IDS = {"claude": "claude_code:tallybook", "codex": "codex:tallybook"}


class Paused(Exception):
    pass


def check_pause() -> None:
    p = os.environ.get("CG_PAUSE_FILE")
    if p and Path(p).exists():
        raise Paused(p)


def meko_suffix(conversation_id: str, agent: str) -> str:
    return (f"\n\nMeko session: pass conversation_id \"{conversation_id}\" and agent_id \"{AGENT_IDS[agent]}\" "
            f"on every Meko call.")


class AgentFailed(RuntimeError):
    pass


def run_sprint(out: Path, condition: str, order: str, datapack: str = "", datapack_id: str = "",
               tasks: list[Task] | None = None, python: str = sys.executable, log=print,
               lag: bool = False) -> list[dict]:
    """Run the tasks in order.

    lag=False ("merged"): each task starts from main after the previous task was merged.
    lag=True ("review lag"): tasks run in teach/apply pairs; both start from the same main, so the apply
    session runs while the teach change is still waiting for review. Both are merged afterwards.
    """
    tasks = tasks or SPRINT
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    ws = out / "ws"
    workspace.create(ws, condition, datapack, datapack_id)
    rows: list[dict] = []
    env_extra = {"PATH": str(Path(python).parent) + os.pathsep + os.environ.get("PATH", ""),
                 "PYTHONDONTWRITEBYTECODE": "1"}
    ctx = dict(out=out, ws=ws, condition=condition, order=order, datapack_id=datapack_id, python=python,
               env_extra=env_extra, log=log, scenario="review-lag" if lag else "merged")

    partial = out / "results.partial.json"

    def save(row: dict) -> None:
        rows.append(row)
        partial.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        if row["returncode"] != 0:  # e.g. a usage limit: the sprint is not valid, stop instead of going on
            raise AgentFailed(f"{row['task']} {row['agent']} exited {row['returncode']}; see {out}/logs")

    def finish() -> list[dict]:
        partial.replace(out / "results.json")  # only a complete sprint gets results.json
        return rows

    if not lag:
        for task in tasks:
            base = workspace.head(ws)
            save(run_task(task, base, **ctx))
        return finish()
    i = 0
    while i < len(tasks):
        group = tasks[i:i + 2] if tasks[i].kind == "teach" and i + 1 < len(tasks) else tasks[i:i + 1]
        base = workspace.head(ws)
        branches = []
        for task in group:
            workspace.git(ws, "checkout", "-q", "-b", f"{task.id.lower()}-branch", base)
            row = run_task(task, base, **ctx)
            branches.append(f"{task.id.lower()}-branch")
            workspace.git(ws, "checkout", "-q", "main")
            save(row)
        for br, row in zip(branches, rows[-len(branches):]):
            row["merged"] = workspace.merge_branch(ws, br)
        partial.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        i += len(group)
    return finish()


def run_task(task: Task, base: str, *, out: Path, ws: Path, condition: str, order: str, datapack_id: str,
             python: str, env_extra: dict, log, scenario: str) -> dict:
    check_pause()
    agent = agent_for(task, order)
    prompt = task.prompt + COMMON
    meko = None
    if condition == "meko":
        meko = Meko(agent_id=AGENT_IDS[agent])
        meko.conversation(title=f"{task.id} {task.title} ({agent})", datapack_id=datapack_id,
                          session_id=f"cg-{out.name}-{task.id}-{uuid.uuid4().hex[:8]}",
                          metadata={"task": task.id, "agent": agent, "order": order, "kind": task.kind,
                                    "scenario": scenario})
        prompt += meko_suffix(meko.conversation_id, agent)
    log(f"[{scenario}/{condition}/{order}] {task.id} {task.kind} {task.decision} -> {agent}")
    rec = run_agent(agent, ws, prompt, condition == "meko", out / "logs" / f"{task.id}-{agent}.jsonl", env_extra)
    head = workspace.merge(ws, f"{task.id} {task.title} ({agent})")
    review = checker.review(ws, base, task.id, python=python)
    summary = trace.summarize(rec.meko_calls)
    evidence = trace.decision_evidence(task.decision, summary)
    changed = workspace.git(ws, "diff", "--name-only", base, head).split()
    row = {"scenario": scenario, "condition": condition, "order": order, "task": task.id, "kind": task.kind,
           "decision": task.decision, "agent": agent, "model": rec.model, "returncode": rec.returncode,
           "seconds": rec.seconds, "tokens": rec.tokens, "shell_commands": rec.shell_commands,
           "meko_tools": summary["tools"], "knowledge_read": summary["knowledge_read"],
           "memories_read": summary["memories_read"], "memories_written": summary["memories_written"],
           "decision_evidence": evidence, "rules_files_edited": [f for f in ("CLAUDE.md", "AGENTS.md") if f in changed],
           "files_changed": changed, "findings": review["findings"], "decision_check": review["decision"],
           "tests": review["tests"], "base": base, "commit": head, "final": rec.final[-1500:]}
    if meko is not None:
        try:
            row["meko"] = record_in_meko(meko, datapack_id, task, prompt, rec.final, row, ws, base, head)
        except MekoError as e:
            row["meko"] = {"error": str(e)[:300]}
    log(f"    rc={rec.returncode} {rec.seconds}s decision={review['decision']['status']} "
        f"findings={len(review['findings'])} tests={'ok' if review['tests']['passed'] else 'FAIL'} "
        f"meko_calls={len(summary['tools'])}")
    return row


def record_in_meko(meko: Meko, datapack_id: str, task: Task, prompt: str, final: str, row: dict,
                   ws: Path, base: str, head: str) -> dict:
    """Store the session as a Meko conversation turn with its decision trace, and the patch as an artifact."""
    patch = workspace.git(ws, "diff", base, head).encode()
    art = meko.call("artifact_put", datapack_id=datapack_id, filename=f"{task.id}-{row['agent']}.patch",
                    content_base64=base64.b64encode(patch).decode(), content_type="text/x-diff") if patch else {}
    art_hash = (art or {}).get("content_hash") or (art or {}).get("hash") if isinstance(art, dict) else None
    ev = row["decision_evidence"]
    reasoning = (
        f"Knowledge used: {', '.join(row['knowledge_read']) or 'none'}. "
        f"Memories read: {', '.join(f'{m['id'][:8]} by {m['writer']}' for m in row['memories_read']) or 'none'}. "
        f"Memories written: {len(row['memories_written'])}. "
        f"Decision {task.decision} check: {row['decision_check']['status']} ({row['decision_check']['evidence']}); "
        f"decision memory read: {', '.join(f'{m['id'][:8]} by {m['writer']}' for m in ev['read']) or 'no'}. "
        f"Review findings: {', '.join(sorted({f['rule'] for f in row['findings']})) or 'none'}. "
        f"Tests: {row['tests']['summary']}.")
    plan = [f"search Meko: {t}" for t in row["meko_tools"] if "search" in t] + \
           [f"implement {task.title}", "run tests", "review against team memory", f"merge {head[:8]}"]
    meko.call("conversation_add_message", datapack_id=datapack_id, conversation_id=meko.conversation_id,
              input=prompt, output=final or "(no final message)", reasoning=reasoning, plan=plan,
              metadata=json.dumps({"task": task.id, "decision_status": row["decision_check"]["status"],
                                   "findings": len(row["findings"]), "patch_artifact": art_hash}))
    tok = row["tokens"] or {}
    if tok.get("input") or tok.get("output"):
        meko.call("track_token_usage", datapack_id=datapack_id, conversation_id=meko.conversation_id,
                  name=f"{row['agent']} session", model=row["model"], input_tokens=int(tok.get("input", 0)),
                  output_tokens=int(tok.get("output", 0)),
                  total_tokens=int(tok.get("input", 0)) + int(tok.get("output", 0)))
    return {"conversation_id": meko.conversation_id, "patch_artifact": art_hash}
