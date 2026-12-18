from tallybook.ledger import record_expense
from tallybook.money import Money
from tallybook.storage.repository import JsonFileRepository


def test_storage_round_trip(tmp_path, trip):
    record_expense(trip, payer_id="ben", amount=Money(1234), participant_ids=["ana", "ben"], description="fondue")
    repo = JsonFileRepository(tmp_path)
    repo.save(trip)
    loaded = repo.load(trip.id)
    assert loaded.members.keys() == trip.members.keys()
    assert loaded.expenses[0].amount == Money(1234)
    assert loaded.expenses[0].created_at == trip.expenses[0].created_at
