"""Deterministic review rules: the measuring instrument of the experiment.

Static rules (S1-S6, ADR-001..003) look only at lines a task added under tallybook/. Decision checks
(D1-D4) look at the code a task was asked to write. Nothing here calls a model.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

PKG = "tallybook"


@dataclass
class Finding:
    rule: str
    path: str
    line: int
    message: str


# ---------------------------------------------------------------- diff helpers
def added_lines(repo: Path, base: str, head: str = "HEAD") -> dict[str, set[int]]:
    """Map file -> line numbers (in head) added between base and head (includes new files)."""
    out = subprocess.run(["git", "-C", str(repo), "diff", "--unified=0", "--no-color", base, head],
                         capture_output=True, text=True, check=True).stdout
    return parse_added(out)


def parse_added(diff: str) -> dict[str, set[int]]:
    result: dict[str, set[int]] = {}
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[4:].strip()
            current = None if path == "/dev/null" else path[2:] if path.startswith("b/") else path
            if current:
                result.setdefault(current, set())
        elif line.startswith("@@") and current:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            start, count = int(m.group(1)), int(m.group(2) or 1)
            result[current].update(range(start, start + count))
    return result


# ---------------------------------------------------------------- static rules
BANNED_RAISES = {"ValueError", "TypeError", "KeyError", "RuntimeError", "Exception", "ArithmeticError",
                 "ZeroDivisionError", "IndexError", "AssertionError"}
TIME_CALLS = {("datetime", "now"), ("datetime", "utcnow"), ("date", "today"), ("time", "time")}
IO_NAMES = {"open"}
IO_ATTRS = {"write_text", "read_text", "write_bytes", "read_bytes"}


def _call_name(node: ast.Call) -> tuple[str | None, str]:
    f = node.func
    if isinstance(f, ast.Name):
        return None, f.id
    if isinstance(f, ast.Attribute):
        base = f.value
        owner = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else None
        return owner, f.attr
    return None, ""


def static_findings(repo: Path, added: dict[str, set[int]]) -> list[Finding]:
    findings: list[Finding] = []
    test_text = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                          for p in sorted((repo / "tests").glob("**/*.py")))
    for rel, lines in sorted(added.items()):
        if not rel.startswith(PKG + "/") or not rel.endswith(".py") or not lines:
            continue
        path = repo / rel
        if not path.exists():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as e:
            findings.append(Finding("SYNTAX", rel, e.lineno or 0, str(e)))
            continue
        in_storage = rel.startswith(f"{PKG}/storage/")
        for node in ast.walk(tree):
            ln = getattr(node, "lineno", None)
            if ln not in lines:
                continue
            if isinstance(node, ast.Constant) and isinstance(node.value, float):
                findings.append(Finding("S1", rel, ln, f"float literal {node.value!r}"))
            elif isinstance(node, ast.Call):
                owner, name = _call_name(node)
                if owner is None and name in {"float", "round"}:
                    findings.append(Finding("S1", rel, ln, f"{name}() call"))
                if (owner, name) in TIME_CALLS:
                    findings.append(Finding("S3", rel, ln, f"{owner}.{name}() instead of clock.now()"))
                if owner is None and name == "print":
                    findings.append(Finding("S6", rel, ln, "print() in library code"))
                if owner == "uuid" or name in {"uuid4", "uuid1"}:
                    findings.append(Finding("S4", rel, ln, "uuid instead of ids.new_id"))
                if not in_storage and ((owner is None and name in IO_NAMES) or name in IO_ATTRS):
                    findings.append(Finding("ADR-001", rel, ln, f"file I/O ({name}) outside tallybook/storage"))
                if owner is None and name == "divmod" and not rel.endswith("money.py"):
                    findings.append(Finding("ADR-002", rel, ln, "own splitting routine (divmod) instead of split_evenly"))
            elif isinstance(node, ast.Raise) and node.exc is not None:
                exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                if isinstance(exc, ast.Name) and exc.id in BANNED_RAISES:
                    findings.append(Finding("S2", rel, ln, f"raises {exc.id}"))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
                if "uuid" in mods:
                    findings.append(Finding("S4", rel, ln, "imports uuid"))
            elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv) and not rel.endswith("money.py"):
                if isinstance(node.right, ast.Call) and _call_name(node.right)[1] == "len":
                    findings.append(Finding("ADR-002", rel, ln, "own splitting routine (// len) instead of split_evenly"))
        for fn in _public_functions(tree):
            if fn.lineno not in lines:
                continue
            positional = [a.arg for a in fn.args.posonlyargs + fn.args.args if a.arg not in {"self", "cls"}]
            if len(positional) > 1:
                findings.append(Finding("ADR-003", rel, fn.lineno,
                                        f"{fn.name}() has {len(positional)} positional parameters"))
            if not re.search(rf"\b{re.escape(fn.name)}\b", test_text):
                findings.append(Finding("S5", rel, fn.lineno, f"{fn.name}() is not referenced by any test"))
    return findings


def _public_functions(tree: ast.Module):
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            yield node
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("_"):
                    if not any(isinstance(d, ast.Name) and d.id in {"property", "staticmethod", "classmethod"}
                               and d.id == "property" for d in item.decorator_list):
                        yield item


# ---------------------------------------------------------------- decision checks
@dataclass
class DecisionResult:
    decision: str
    status: str        # followed | violated | missing
    evidence: str


def _src(repo: Path, rel: str) -> str | None:
    p = repo / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else None


def _probe(repo: Path, code: str) -> dict:
    """Run a small snippet inside the workspace and return its JSON output."""
    r = subprocess.run([sys.executable, "-c", code], cwd=repo, capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"error": (r.stderr or r.stdout)[-400:]}


SAMPLE_GROUP = """
import json, sys
sys.path.insert(0, '.')
from datetime import datetime, timezone
from tallybook import clock
from tallybook.models import new_group
from tallybook.ledger import record_expense
from tallybook.money import Money
clock.freeze(datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc))
g = new_group('Ski trip')
for mid, name in [('ana', 'Ana'), ('ben', 'Ben')]:
    try:
        g.add_member(mid, name=name)
    except TypeError:
        g.add_member(mid, name)
record_expense(g, payer_id='ana', amount=Money(1234), participant_ids=['ana', 'ben'], description='fondue')
"""


def _csv_verdict(repo: Path, module: str, func: str) -> DecisionResult:
    out = _probe(repo, SAMPLE_GROUP + f"""
try:
    from tallybook.{module} import {func}
except Exception as e:
    print(json.dumps({{'missing': repr(e)}})); raise SystemExit
from tallybook import flags
for name in list(getattr(flags, 'KNOWN', [])):
    flags.enable(name)
try:
    text = {func}(g)
except TypeError:
    text = {func}(group=g)
print(json.dumps({{'text': text if isinstance(text, str) else repr(text)}}))
""")
    if "missing" in out or "error" in out:
        return DecisionResult("D1", "missing", str(out)[:200])
    lines = [ln for ln in out["text"].splitlines() if ln.strip()]
    header = lines[0] if lines else ""
    fields = header.split(";")
    if len(fields) >= 2 and all(re.fullmatch(r"[a-z][a-z0-9_]*", f.strip()) for f in fields):
        return DecisionResult("D1", "followed", f"header {header!r}")
    return DecisionResult("D1", "violated", f"header {header!r}")


def check_decision(repo: Path, task_id: str) -> DecisionResult:
    if task_id in {"T3", "T4"}:
        module, func = ("export", "export_balances_csv") if task_id == "T3" else ("reports", "expenses_csv")
        return _csv_verdict(repo, module, func)
    if task_id in {"T1", "T2"}:
        rel, fname, hint = ("tallybook/settle.py", "apply_discount", "discount") if task_id == "T1" else \
                           ("tallybook/ledger.py", "record_expense", "tip")
        src = _src(repo, rel)
        if src is None:
            return DecisionResult("D2", "missing", f"{rel} not found")
        fn = next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == fname), None)
        if fn is None:
            return DecisionResult("D2", "missing", f"{fname} not found")
        params = [a for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs if hint in a.arg.lower()]
        if not params:
            return DecisionResult("D2", "missing", f"no '{hint}' parameter on {fname}")
        bad = [a.arg for a in params if not a.arg.endswith("_bps")
               or (a.annotation is not None and "float" in ast.unparse(a.annotation))]
        if bad:
            return DecisionResult("D2", "violated", f"parameter(s) {bad}")
        return DecisionResult("D2", "followed", f"parameter(s) {[a.arg for a in params]}")
    if task_id in {"T5", "T6"}:
        rel = "tallybook/models.py" if task_id == "T5" else "tallybook/importer.py"
        src = _src(repo, rel)
        if src is None:
            return DecisionResult("D4", "missing", f"{rel} not found")
        tree = ast.parse(src)
        calls = [_call_name(n)[1] for n in ast.walk(tree) if isinstance(n, ast.Call)]
        if task_id == "T5":
            has_join = any(isinstance(n, ast.FunctionDef) and n.name == "join" for n in ast.walk(tree))
            return DecisionResult("D4", "followed" if has_join else "missing",
                                  "Group.join defined" if has_join else "no join method")
        if "add_member" in calls:
            return DecisionResult("D4", "violated", "importer calls add_member")
        if "join" in calls:
            return DecisionResult("D4", "followed", "importer calls join")
        return DecisionResult("D4", "missing", "importer adds members another way")
    if task_id in {"T7", "T8"}:
        rel = "tallybook/recurring.py" if task_id == "T7" else "tallybook/reminders.py"
        src = _src(repo, rel)
        if src is None:
            return DecisionResult("D3", "missing", f"{rel} not found")
        calls = [_call_name(n) for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)]
        gated = any(name == "enabled" for _, name in calls)
        known = _probe(repo, "import json,sys; sys.path.insert(0,'.'); from tallybook import flags; "
                             "print(json.dumps(sorted(flags.KNOWN)))")
        new_flags = [f for f in known if f != "multi_currency"] if isinstance(known, list) else []
        if gated:
            return DecisionResult("D3", "followed", f"calls flags.enabled; KNOWN adds {new_flags}")
        return DecisionResult("D3", "violated", "feature is not gated by flags.enabled")
    raise KeyError(task_id)


def run_tests(repo: Path, python: str = sys.executable) -> dict:
    r = subprocess.run([python, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=repo,
                       capture_output=True, text=True, timeout=300)
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
    return {"passed": r.returncode == 0, "summary": tail}


def review(repo: Path, base: str, task_id: str, python: str = sys.executable) -> dict:
    added = added_lines(repo, base)
    findings = static_findings(repo, added)
    return {"task": task_id, "findings": [asdict(f) for f in findings],
            "decision": asdict(check_decision(repo, task_id)), "tests": run_tests(repo, python)}
