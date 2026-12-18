import pytest

from tallybook.errors import InvalidAmount
from tallybook.money import Money, split_evenly


def test_money_parse_handles_cents():
    assert Money.parse("12.34").cents == 1234
    assert Money.parse("7").cents == 700
    assert Money.parse("-0.5").cents == -50


def test_money_parse_rejects_garbage():
    with pytest.raises(InvalidAmount):
        Money.parse("1.234")


def test_money_rejects_float_cents():
    with pytest.raises(InvalidAmount):
        Money(12.5)


def test_money_split_gives_leftover_to_first_sorted_ids():
    parts = split_evenly(Money(100), ["cy", "ana", "ben"])
    assert [parts[k].cents for k in ("ana", "ben", "cy")] == [34, 33, 33]
