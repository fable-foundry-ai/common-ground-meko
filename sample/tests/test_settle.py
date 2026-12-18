from tallybook.ledger import record_expense
from tallybook.money import Money
from tallybook.settle import settle_up


def test_settle_up_pays_back_the_payer(trip):
    record_expense(trip, payer_id="ana", amount=Money(9000), participant_ids=["ana", "ben", "cy"])
    transfers = settle_up(trip)
    assert sorted((t.from_id, t.to_id, t.amount.cents) for t in transfers) == [
        ("ben", "ana", 3000), ("cy", "ana", 3000)]


def test_settle_up_empty_group_has_no_transfers(trip):
    assert settle_up(trip) == []
