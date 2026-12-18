import subprocess
from pathlib import Path

import pytest

from commonground import checker, workspace


@pytest.fixture
def repo(tmp_path):
    ws = tmp_path / "ws"
    base = workspace.create(ws, "files")
    return ws, base


def write(ws: Path, rel: str, text: str) -> None:
    (ws / rel).parent.mkdir(parents=True, exist_ok=True)
    (ws / rel).write_text(text, encoding="utf-8")


def test_parse_added_counts_new_lines():
    diff = "+++ b/tallybook/x.py\n@@ -0,0 +1,3 @@\n+a\n+b\n+c\n+++ b/tests/t.py\n@@ -4 +5,0 @@\n"
    assert checker.parse_added(diff) == {"tallybook/x.py": {1, 2, 3}, "tests/t.py": set()}


def test_static_rules_flag_violations_only_in_added_code(repo):
    ws, base = repo
    write(ws, "tallybook/bad.py", (
        "import uuid\nfrom datetime import datetime\n\n"
        "def charge(group, rate):\n"
        "    print('x')\n"
        "    if rate < 0:\n        raise ValueError('neg')\n"
        "    when = datetime.now()\n"
        "    open('f.txt', 'w')\n"
        "    return round(rate * 0.5)\n"))
    workspace.merge(ws, "bad")
    rules = {f.rule for f in checker.static_findings(ws, checker.added_lines(ws, base))}
    assert rules == {"S1", "S2", "S3", "S4", "S5", "S6", "ADR-001", "ADR-003"}


def test_clean_change_has_no_findings(repo):
    ws, base = repo
    write(ws, "tallybook/good.py", (
        "from tallybook.errors import InvalidInput\n\n"
        "def charge(group, *, rate_bps: int) -> int:\n"
        "    if rate_bps < 0:\n        raise InvalidInput('negative rate')\n"
        "    return rate_bps\n"))
    write(ws, "tests/test_good.py", "from tallybook.good import charge\n\ndef test_good_charge():\n    assert charge(None, rate_bps=1) == 1\n")
    workspace.merge(ws, "good")
    assert checker.static_findings(ws, checker.added_lines(ws, base)) == []


def test_decision_d2_detects_float_percentage(repo):
    ws, _ = repo
    src = (ws / "tallybook/ledger.py").read_text()
    write(ws, "tallybook/ledger.py", src.replace('description: str = "") -> Expense:',
                                                 'description: str = "", tip_percent: float = 0.0) -> Expense:'))
    assert checker.check_decision(ws, "T2").status == "violated"
    write(ws, "tallybook/ledger.py", src.replace('description: str = "") -> Expense:',
                                                 'description: str = "", tip_bps: int = 0) -> Expense:'))
    assert checker.check_decision(ws, "T2").status == "followed"


def test_decision_d1_reads_csv_header(repo):
    ws, _ = repo
    write(ws, "tallybook/reports.py", "def expenses_csv(group):\n    return 'recorded_at;payer_id;amount_cents\\n'\n")
    assert checker.check_decision(ws, "T4").status == "followed"
    write(ws, "tallybook/reports.py", "def expenses_csv(group):\n    return 'Date,Payer,Amount\\n'\n")
    assert checker.check_decision(ws, "T4").status == "violated"


def test_decision_d4_and_d3(repo):
    ws, _ = repo
    write(ws, "tallybook/importer.py", "def import_members(group, *, rows):\n    for r in rows:\n        group.add_member(r['id'], name=r['name'])\n")
    assert checker.check_decision(ws, "T6").status == "violated"
    write(ws, "tallybook/reminders.py", "from tallybook import flags\n\ndef due_reminders(group, *, now):\n    if not flags.enabled('reminders'):\n        return []\n    return []\n")
    assert checker.check_decision(ws, "T8").status == "followed"
    assert checker.check_decision(ws, "T7").status == "missing"


def test_sample_test_suite_passes(repo):
    ws, _ = repo
    assert checker.run_tests(ws)["passed"]


def test_merge_branch_reports_conflicts(repo):
    ws, base = repo
    workspace.git(ws, "checkout", "-q", "-b", "a", base)
    write(ws, "tallybook/x.py", "A = 1\n")
    workspace.merge(ws, "a")
    workspace.git(ws, "checkout", "-q", "-b", "b", base)
    write(ws, "tallybook/x.py", "A = 2\n")
    workspace.merge(ws, "b")
    workspace.git(ws, "checkout", "-q", "main")
    assert workspace.merge_branch(ws, "a") == "merged"
    assert workspace.merge_branch(ws, "b") == "conflict"
    assert (ws / "tallybook/x.py").read_text() == "A = 1\n"
