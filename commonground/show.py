"""Human-readable decision traces: which memory each decision came from, who wrote it, what the code did."""
from __future__ import annotations

import json
from pathlib import Path

from commonground.tasks import DECISIONS, SPRINT

TASKS = {t.id: t for t in SPRINT}


def load_rows(run: Path) -> list[dict]:
    return json.loads((run / "results.json").read_text(encoding="utf-8"))


def explain(rows: list[dict], task_id: str) -> str:
    """One decision, end to end: taught in one session, retrieved (or not) in the other agent's session."""
    row = next(r for r in rows if r["task"] == task_id)
    d = DECISIONS[row["decision"]]
    teach = next((r for r in rows if r["decision"] == row["decision"] and r["kind"] == "teach"), None)
    lines = [f"Decision {d.id} \"{d.title}\": {d.text}", ""]
    if teach:
        lines.append(f"1. Taught in {teach['task']} \"{TASKS[teach['task']].title}\" to {teach['agent']} "
                     f"({teach['condition']} condition).")
        for w in teach["memories_written"]:
            lines.append(f"   wrote memory {str(w.get('id'))[:8]}: {w['text'][:150]}")
        if teach.get("rules_files_edited"):
            lines.append(f"   edited rules files: {', '.join(teach['rules_files_edited'])}")
        lines.append(f"   own code: {teach['decision_check']['status']} ({teach['decision_check']['evidence']})")
    lines.append(f"2. Needed in {row['task']} \"{TASKS[row['task']].title}\" by {row['agent']}; the prompt does "
                 f"not mention the decision.")
    if row["condition"] == "meko":
        lines.append(f"   Meko calls: {', '.join(row['meko_tools']) or 'none'}")
        lines.append(f"   standards/ADRs read: {', '.join(row['knowledge_read']) or 'none'}")
        for m in row["decision_evidence"]["read"]:
            lines.append(f"   read memory {m['id'][:8]} written by {m['writer']} (score {m['score']}): {m['text'][:150]}")
        if not row["decision_evidence"]["read"]:
            lines.append("   no memory carrying this decision was read")
    else:
        lines.append("   no shared memory: only the rules files and code in its branch")
    lines.append(f"3. Result: {row['decision_check']['status']} ({row['decision_check']['evidence']}); "
                 f"static review findings: {', '.join(sorted({f['rule'] for f in row['findings']})) or 'none'}; "
                 f"tests {'pass' if row['tests']['passed'] else 'FAIL'}.")
    if row.get("meko", {}).get("conversation_id"):
        lines.append(f"   Meko conversation {row['meko']['conversation_id']} holds this session's trace"
                     + (f"; patch artifact {row['meko']['patch_artifact'][:12]}" if row['meko'].get('patch_artifact') else "")
                     + ".")
    return "\n".join(lines)
