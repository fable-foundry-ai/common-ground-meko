import pytest

from tallybook.errors import InvalidAmount, UnknownMember
from tallybook.ledger import balances, record_expense
from tallybook.money import Money


def test_ledger_balances_after_one_expense(trip):
    record_expense(trip, payer_id="ana", amount=Money(9000), participant_ids=["ana", "ben", "cy"])
    bal = balances(trip)
    assert {k: v.cents for k, v in bal.items()} == {"ana": 6000, "ben": -3000, "cy": -3000}


def test_ledger_rejects_unknown_member(trip):
    with pytest.raises(UnknownMember):
        record_expense(trip, payer_id="zed", amount=Money(100), participant_ids=["ana"])


def test_ledger_rejects_non_positive_amount(trip):
    with pytest.raises(InvalidAmount):
        record_expense(trip, payer_id="ana", amount=Money(0), participant_ids=["ana"])
