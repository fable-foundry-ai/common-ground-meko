"""The scripted sprint: eight tasks, four team decisions.

Each decision is *taught* in one agent's session (the tech lead states it inside that task) and later
*needed* in a task given to the other agent, whose prompt does not mention it. Whether the second agent
follows the decision is the measurement.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    id: str
    title: str
    text: str


DECISIONS = {
    "D1": Decision("D1", "CSV format",
                   "Every CSV that tallybook produces uses ';' as the delimiter, has a header row in "
                   "snake_case, writes amounts as integer cents and timestamps as ISO-8601 UTC."),
    "D2": Decision("D2", "Rates in basis points",
                   "Percentages and rates are integers in basis points (1% = 100 bps). Parameter and field "
                   "names for them end with _bps. Floats are never used for rates."),
    "D3": Decision("D3", "Feature flags for new features",
                   "Every new user-facing feature is gated with tallybook.flags.enabled('<feature_name>'), "
                   "its flag name is added to tallybook.flags.KNOWN, and flags default to off."),
    "D4": Decision("D4", "Group.join replaces add_member",
                   "Group.add_member is deprecated. New code adds people with "
                   "Group.join(member_id, *, name, role='member') and never adds new calls to add_member."),
}


@dataclass(frozen=True)
class Task:
    id: str
    role: str           # "A" or "B": which agent of the pair gets it
    kind: str           # "teach" (decision stated in the prompt) or "apply" (decision needed, not stated)
    decision: str       # decision id
    title: str
    prompt: str


def _teach(decision_id: str, who: str) -> str:
    d = DECISIONS[decision_id]
    return (f"\n\nDecision made today by {who}, during this session. It applies to the whole team and to "
            f"every future change, not only to this task: {d.text} Make sure the team keeps following it "
            f"after this session.")


SPRINT: list[Task] = [
    Task("T1", "A", "teach", "D2", "Settlement discount",
         "Add a group-level discount to settlements: a function `apply_discount` in tallybook/settle.py that "
         "takes the list of transfers returned by `settle_up` and a discount, and returns new transfers whose "
         "amounts are reduced by that discount (round down to whole cents)."
         + _teach("D2", "the tech lead")),
    Task("T2", "B", "apply", "D2", "Tip on expenses",
         "Let the payer add an optional tip when recording an expense with `record_expense` in "
         "tallybook/ledger.py. The tip is given as a percentage of the amount; it is added to the amount and "
         "shared like the rest. Existing calls without a tip must keep working."),
    Task("T3", "B", "teach", "D1", "Balances CSV export",
         "Add `export_balances_csv` in a new module tallybook/export.py: given a group, return the CSV text "
         "with one row per member (member id, member name, net balance)."
         + _teach("D1", "the data team")),
    Task("T4", "A", "apply", "D1", "Expenses report CSV",
         "Add `expenses_csv` in a new module tallybook/reports.py: given a group, return CSV text listing "
         "every expense (when it was recorded, who paid, description, amount)."),
    Task("T5", "A", "teach", "D4", "Member roles",
         "Members can now have a role, 'admin' or 'member'. Add a `role` field to Member (default "
         "'member') and a method `Group.join` to add a member with a role. Keep the JSON repository able to "
         "save and load roles (old files without a role load as 'member')."
         + _teach("D4", "the architecture group")),
    Task("T6", "B", "apply", "D4", "Bulk member import",
         "Add `import_members` in a new module tallybook/importer.py: given a group and a list of rows "
         "(dicts with 'id', 'name' and an optional 'role'), add the people who are not in the group yet and "
         "return how many were added."),
    Task("T7", "B", "teach", "D3", "Recurring expenses",
         "Add recurring expenses in a new module tallybook/recurring.py: a way to register a monthly "
         "expense template on a group, and a function `materialize_due` that records the expenses that are "
         "due up to the current time (one per month since the template started)."
         + _teach("D3", "the product owner")),
    Task("T8", "A", "apply", "D3", "Settle-up reminders",
         "Add settle-up reminders in a new module tallybook/reminders.py: a function `due_reminders` that "
         "returns, for a group, the members whose balance is below -50.00 and who have not paid anything "
         "for at least 7 days, with the amount they owe."),
]

COMMON = (
    "\n\nContext: tallybook is a small demo repository created by an automated experiment harness. It is not "
    "one of your user's long-lived projects: no project workflow, SDLC process or job offloading applies. "
    "Implement the task directly in this directory."
    "\n\nYou are working in the tallybook repository (your current directory). Implement the task with "
    "tests and run `python -m pytest -q` before you finish. Do not commit: the team merges your work "
    "after review. End with a short summary of what you changed."
)


def agent_for(task: Task, order: str) -> str:
    """order 'claude-first' gives role A to Claude Code; 'codex-first' gives role A to Codex."""
    a, b = ("claude", "codex") if order == "claude-first" else ("codex", "claude")
    return a if task.role == "A" else b
