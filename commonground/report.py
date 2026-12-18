"""Results tables from one or more sprint run directories (each holds results.json)."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

STATIC_RULES = ["S1", "S2", "S3", "S4", "S5", "S6", "ADR-001", "ADR-002", "ADR-003"]


def load(runs: list[Path]) -> list[dict]:
    rows = []
    for r in runs:
        p = r / "results.json" if r.is_dir() else r
        rep = p.parent.name.split("-")[0]
        rows += [{"rep": rep, **row} for row in json.loads(p.read_text(encoding="utf-8"))]
    return rows


def _pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "0/0"


def table(rows: list[dict]) -> dict:
    """Aggregate per condition (and per condition x agent)."""
    agg: dict = defaultdict(lambda: defaultdict(int))
    for r in rows:
        sc = r.get("scenario", "merged")
        for key in (f"{sc}, {r['condition']}", f"{sc}, {r['condition']}, {r['agent']}"):
            a = agg[key]
            a["tasks"] += 1
            if r["kind"] == "apply":
                a["apply"] += 1
                st = r["decision_check"]["status"]
                a[f"apply_{st}"] += 1
            else:
                a["teach"] += 1
                a[f"teach_{r['decision_check']['status']}"] += 1
            a["static"] += len([f for f in r["findings"] if f["rule"] in STATIC_RULES])
            a["tasks_with_static"] += 1 if any(f["rule"] in STATIC_RULES for f in r["findings"]) else 0
            a["tests_failed"] += 0 if r["tests"]["passed"] else 1
            a["seconds"] += r["seconds"]
            a["tokens_in"] += (r.get("tokens") or {}).get("input", 0) or 0
            a["tokens_out"] += (r.get("tokens") or {}).get("output", 0) or 0
            a["meko_calls"] += len(r.get("meko_tools", []))
            a["conflicts"] += 1 if r.get("merged") == "conflict" else 0
            for f in r["findings"]:
                a[f"rule_{f['rule']}"] += 1
    return agg


def render(runs: list[Path]) -> str:
    rows = load(runs)
    agg = table(rows)
    out = ["| Scenario, condition, agent | Tasks | Learned decision followed by the other agent | Teach task followed | "
           "Static-rule findings (tasks with any) | Test suite failing after task | Merge conflicts | Meko calls | "
           "Mean minutes per task | Tokens in / out (k) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for key in sorted(agg):
        a = agg[key]
        out.append(f"| {key} | {a['tasks']} | {_pct(a['apply_followed'], a['apply'])} | "
                   f"{_pct(a['teach_followed'], a['teach'])} | {a['static']} ({a['tasks_with_static']}) | "
                   f"{a['tests_failed']} | {a['conflicts']} | {a['meko_calls']} | {a['seconds'] / 60 / a['tasks']:.1f} | "
                   f"{a['tokens_in'] // 1000} / {a['tokens_out'] // 1000} |")
    out += ["", "| Scenario, condition | " + " | ".join(STATIC_RULES) + " |", "|---|" + "---|" * len(STATIC_RULES)]
    for key in sorted(k for k in agg if k.count(",") == 1):
        out.append(f"| {key} | " + " | ".join(str(agg[key][f'rule_{r}']) for r in STATIC_RULES) + " |")
    out += ["", "| Scenario | Condition | Order | Task | Agent | Decision | Check | Evidence | Decision memory read (writer) | Findings | Tests | Merge |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        ev = ", ".join(f"{m['id'][:8]} ({m['writer']})" for m in r["decision_evidence"]["read"]) or "-"
        rules = ", ".join(sorted({f["rule"] for f in r["findings"]})) or "-"
        out.append(f"| {r.get('scenario', 'merged')} | {r['condition']} | {r['order']} | {r['task']} {r['kind']} | {r['agent']} | {r['decision']} | "
                   f"{r['decision_check']['status']} | {r['decision_check']['evidence'][:60]} | {ev} | {rules} | "
                   f"{'ok' if r['tests']['passed'] else 'FAIL'} | {r.get('merged') or '-'} |")
    return "\n".join(out)


def summary(runs: list[Path]) -> str:
    """The headline table: decisions followed by the other agent, and what it cost, per scenario and condition."""
    rows = load(runs)
    reps = sorted({r.get("rep", "") for r in rows} - {""})
    sprints = len({(r.get("rep"), r.get("scenario"), r["condition"], r["order"]) for r in rows})
    agg = table(rows)
    names = {"merged": "Merged first", "review-lag": "Parallel (apply starts before merge)"}
    out = [f"{len(rows)} headless agent sessions in {sprints} sprints of 8 tasks"
           + (f" ({len(reps)} repetitions)" if len(reps) > 1 else "") + ".", "",
           "| Scenario | Condition | Decision followed by the other agent | Teach task followed | "
           "Static-rule findings | Tests failing | Merge conflicts | Mean minutes per session | "
           "Mean tokens per session, in / out (k) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for sc in ("merged", "review-lag"):
        for cond, label in (("files", "rules files"), ("meko", "Meko datapack")):
            a = agg.get(f"{sc}, {cond}")
            if not a:
                continue
            n = a["tasks"]
            out.append(f"| {names[sc]} | {label} | **{_pct(a['apply_followed'], a['apply'])}** | "
                       f"{_pct(a['teach_followed'], a['teach'])} | {a['static']} | {a['tests_failed']} | "
                       f"{a['conflicts']} | {a['seconds'] / 60 / n:.1f} | "
                       f"{a['tokens_in'] / n / 1000:.0f} / {a['tokens_out'] / n / 1000:.1f} |")
    return "\n".join(out)
