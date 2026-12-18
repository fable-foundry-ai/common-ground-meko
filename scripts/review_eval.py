"""Does the review agent catch what the checker catches? Review the apply tasks of a baseline sprint (rules files,
no Meko during the session) against the team memory of the matching Meko sprint, and compare with the checker.

usage: python scripts/review_eval.py RUN_DIR DATAPACK_NAME OUT_JSON
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from commonground.experiment import check_pause  # noqa: E402
from commonground.meko import Meko  # noqa: E402
from commonground.review import review_change  # noqa: E402


def main(run: Path, datapack: str, out: Path) -> None:
    dp = Meko(agent_id="reviewer:tallybook").find_datapack(datapack)["datapack_id"]
    rows = json.loads((run / "results.json").read_text(encoding="utf-8"))
    results = []
    for r in rows:
        if r["kind"] != "apply":
            continue
        check_pause()
        rv = review_change(run / "ws", r["base"], r["commit"], dp, f"review eval {run.name} {r['task']}")
        memory_findings = [f for f in rv["findings"] if f["rule"].startswith("M:")]
        results.append({"run": run.name, "task": r["task"], "decision": r["decision"],
                        "checker_decision": r["decision_check"]["status"],
                        "checker_static": sorted({f["rule"] for f in r["findings"]}),
                        "review_flags_decision": bool(memory_findings),
                        "review_findings": rv["findings"],
                        "memory_writers": sorted({c.get("writer") or "" for c in rv["used"] if c["id"].startswith("M:")}),
                        "conversation_id": rv["conversation_id"]})
        print(f"{r['task']} checker={r['decision_check']['status']} review_flags_decision={bool(memory_findings)} "
              f"findings={[f['rule'] for f in rv['findings']]}", flush=True)
    prev = json.loads(out.read_text()) if out.exists() else []
    out.write_text(json.dumps(prev + results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]))
