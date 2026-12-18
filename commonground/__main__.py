"""python -m commonground <command>

  seed NAME                         create a datapack and load team/standards.md and team/adr/*.md
  sprint OUT --condition files|meko --order claude-first|codex-first [--lag] [--datapack NAME] [--tasks T1,T2]
  report RUN_DIR [RUN_DIR ...]      print the results tables (markdown)
  review REPO BASE HEAD --datapack NAME   review a change against the team memory (review agent)
  lifecycle WORKSPACE OUT --datapack NAME  one feature from design to merged code (Claude designs, Codex builds)
  explain RUN_DIR TASK              decision trace of one apply task (T2, T4, T6, T8)
  learnings NAME [--promote]        list memories waiting for the lead; --promote moves DECISION ones to Collective Memory
  forget NAME                       wipe the agents' memories and conversations in a datapack (keeps the knowledge base)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from commonground import experiment, report, seed
from commonground.meko import Meko
from commonground.tasks import SPRINT


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="commonground", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seed")
    s.add_argument("name")
    s.add_argument("--description", default="tallybook team memory: standards, ADRs and decisions")
    sp = sub.add_parser("sprint")
    sp.add_argument("out", type=Path)
    sp.add_argument("--condition", choices=["files", "meko"], required=True)
    sp.add_argument("--order", choices=["claude-first", "codex-first"], required=True)
    sp.add_argument("--datapack", default="")
    sp.add_argument("--tasks", default="")
    sp.add_argument("--lag", action="store_true", help="review-lag scenario: apply task starts before the teach change is merged")
    r = sub.add_parser("report")
    r.add_argument("runs", type=Path, nargs="+")
    rv = sub.add_parser("review")
    rv.add_argument("repo", type=Path)
    rv.add_argument("base")
    rv.add_argument("head")
    rv.add_argument("--datapack", required=True)
    lc = sub.add_parser("lifecycle")
    lc.add_argument("workspace", type=Path)
    lc.add_argument("out", type=Path)
    lc.add_argument("--datapack", required=True)
    lc.add_argument("--no-promote", action="store_true")
    ex = sub.add_parser("explain")
    ex.add_argument("run", type=Path)
    ex.add_argument("task")
    le = sub.add_parser("learnings")
    le.add_argument("name")
    le.add_argument("--promote", action="store_true")
    f = sub.add_parser("forget")
    f.add_argument("name")
    a = ap.parse_args(argv)

    if a.cmd == "seed":
        print(seed.seed(a.name, a.description))
    elif a.cmd == "sprint":
        dp_id = ""
        if a.condition == "meko":
            if not a.datapack:
                ap.error("--datapack is required for the meko condition")
            found = Meko().find_datapack(a.datapack)
            if not found:
                ap.error(f"datapack {a.datapack} not found: run `seed` first")
            dp_id = found["datapack_id"]
        tasks = [t for t in SPRINT if not a.tasks or t.id in a.tasks.split(",")]
        try:
            experiment.run_sprint(a.out, a.condition, a.order, a.datapack, dp_id, tasks, lag=a.lag)
        except experiment.Paused as e:
            print(f"paused: {e}")
            return 3
    elif a.cmd in ("review", "lifecycle"):
        found = Meko().find_datapack(a.datapack)
        if not found:
            ap.error(f"datapack {a.datapack} not found")
        if a.cmd == "review":
            import json
            from commonground.review import review_change
            res = review_change(a.repo.resolve(), a.base, a.head, found["datapack_id"])
            print(json.dumps({"context": [c["id"] for c in res["context"]], "findings": res["findings"]}, indent=1))
        else:
            from commonground.lifecycle import run_lifecycle
            try:
                run_lifecycle(a.workspace, found["datapack_id"], a.out, promote=not a.no_promote)
            except experiment.Paused as e:
                print(f"paused: {e}")
                return 3
    elif a.cmd == "explain":
        from commonground.show import explain, load_rows
        print(explain(load_rows(a.run), a.task))
    elif a.cmd == "learnings":
        from commonground import lead
        m = Meko(agent_id="lead:tallybook")
        dp_id = m.find_datapack(a.name)["datapack_id"]
        items = lead.learnings(m, dp_id)
        for it in items:
            mark = "*" if lead.is_decision(it["data"]) else " "
            print(f"{mark} {it['id'][:8]}  {it['agent_id']:<22} {it['data'][:110]}")
        if a.promote:
            res = lead.promote(m, dp_id, [it["id"] for it in items if lead.is_decision(it["data"])])
            print(f"promoted to Collective Memory: {len(res.get('inserted_ids', []))} new, "
                  f"{len(res.get('updated_ids', []))} updated")
    elif a.cmd == "forget":
        m = Meko(agent_id="commonground:forget")
        dp_id = m.find_datapack(a.name)["datapack_id"]
        m.conversation_id = None
        m.conversation(title="forget: reset agent memories and conversations", datapack_id=dp_id)
        convs = m.call("conversation_list", datapack_id=dp_id, limit=200).get("conversations", [])
        agent_ids = {*experiment.AGENT_IDS.values(), "meko_agent", "reviewer:tallybook", "lead:tallybook",
                     *(c["agent_id"] for c in convs)}
        for agent_id in sorted(agent_ids):
            res = m.call("memory_delete_all", datapack_id=dp_id, agent_id=agent_id)
            print("memories", agent_id, res.get("deleted_count"))
        for c in convs:
            if c["id"] != m.conversation_id:
                m.call("conversation_delete", datapack_id=dp_id, conversation_id=c["id"], agent_id=c["agent_id"])
        print("conversations deleted:", len(convs) - 1)
    elif a.cmd == "report":
        print(report.render(a.runs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
