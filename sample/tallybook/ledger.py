"""Recording expenses and computing balances."""
from __future__ import annotations

import logging

from tallybook import ids
from tallybook.errors import InvalidAmount
from tallybook.models import Expense, Group, stamp
from tallybook.money import Money, split_evenly

log = logging.getLogger(__name__)


def record_expense(group: Group, *, payer_id: str, amount: Money, participant_ids: list[str],
                   description: str = "") -> Expense:
    """Record that payer_id paid amount for participant_ids (shared evenly)."""
    if amount.cents <= 0:
        raise InvalidAmount("an expense must be positive")
    group.member(payer_id)
    for pid in participant_ids:
        group.member(pid)
    expense = Expense(id=ids.new_id("exp"), payer_id=payer_id, amount=amount,
                      participant_ids=tuple(participant_ids), description=description,
                      created_at=stamp())
    group.expenses.append(expense)
    log.info("expense %s recorded in %s", expense.id, group.id)
    return expense


def balances(group: Group) -> dict[str, Money]:
    """Net balance per member: positive means the group owes them money."""
    out = {mid: Money(0, group.currency) for mid in group.members}
    for exp in group.expenses:
        out[exp.payer_id] = out[exp.payer_id] + exp.amount
        for mid, share in split_evenly(exp.amount, list(exp.participant_ids)).items():
            out[mid] = out[mid] - share
    return out
