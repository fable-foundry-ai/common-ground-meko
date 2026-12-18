"""Turn balances into a short list of transfers."""
from __future__ import annotations

from dataclasses import dataclass

from tallybook.ledger import balances
from tallybook.models import Group
from tallybook.money import Money


@dataclass(frozen=True)
class Transfer:
    from_id: str
    to_id: str
    amount: Money


def settle_up(group: Group) -> list[Transfer]:
    """Greedy settlement: largest debtor pays largest creditor until everyone is at zero."""
    bal = {mid: m.cents for mid, m in balances(group).items()}
    transfers: list[Transfer] = []
    while True:
        debtors = sorted((c, mid) for mid, c in bal.items() if c < 0)
        creditors = sorted(((c, mid) for mid, c in bal.items() if c > 0), reverse=True)
        if not debtors or not creditors:
            return transfers
        (debt, d_id), (credit, c_id) = debtors[0], creditors[0]
        pay = min(-debt, credit)
        transfers.append(Transfer(d_id, c_id, Money(pay, group.currency)))
        bal[d_id] += pay
        bal[c_id] -= pay
