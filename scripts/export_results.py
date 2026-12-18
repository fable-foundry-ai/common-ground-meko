"""Copy the results of finished runs into results/ (sanitised: no local paths), and write the report.

usage: python scripts/export_results.py RUNS_DIR [RUNS_DIR ...]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from commonground import report  # noqa: E402


def sanitise(obj, runs: Path):
    if isinstance(obj, str):
        s = obj.replace(str(runs), "<runs>").replace(str(Path.home()), "~")
        return re.sub(r"/[\w./-]*/(runs|ws)/", r"<\1>/", s)
    if isinstance(obj, list):
        return [sanitise(x, runs) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitise(v, runs) for k, v in obj.items()}
    return obj


def main(dirs: list[str]) -> None:
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    exported = []
    for d in dirs:
        base = Path(d).resolve()
        # a run directory with a suffix (e.g. ".blocked") is an invalid run kept for the record, not a result
        for run in sorted(p for p in base.iterdir() if (p / "results.json").exists() and "." not in p.name):
            rows = json.loads((run / "results.json").read_text(encoding="utf-8"))
            dest = out / run.name
            dest.mkdir(exist_ok=True)
            (dest / "results.json").write_text(json.dumps(sanitise(rows, base), indent=1), encoding="utf-8")
            exported.append(dest)
        for extra in ("lifecycle.json", "statements-design.md"):
            for f in base.glob(f"*/{extra}"):
                dest = out / f.parent.name
                dest.mkdir(exist_ok=True)
                text = f.read_text(encoding="utf-8")
                (dest / extra).write_text(json.dumps(sanitise(json.loads(text), base), indent=1)
                                          if extra.endswith(".json") else text, encoding="utf-8")
    runs = [p for p in exported if "lifecycle" not in p.name]
    (out / "REPORT.md").write_text("# Results\n\n" + report.summary(runs) + "\n\n## Details\n\n"
                                   + report.render(runs) + "\n", encoding="utf-8")
    extra = Path(__file__).resolve().parents[2] / "runs" / "review-eval.json"
    if extra.exists():
        (out / "review-eval.json").write_text(json.dumps(sanitise(json.loads(extra.read_text()), base), indent=1),
                                              encoding="utf-8")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- results:start -->", "<!-- results:end -->"
    if start in text:
        head, rest = text.split(start, 1)
        readme.write_text(head + start + "\n" + report.summary(runs) + "\n" + end + rest.split(end, 1)[1],
                          encoding="utf-8")
    print(f"exported {len(exported)} runs to {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
