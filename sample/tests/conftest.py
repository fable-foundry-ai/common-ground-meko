from datetime import datetime, timezone

import pytest

from tallybook import clock
from tallybook.models import new_group


@pytest.fixture(autouse=True)
def frozen_clock():
    clock.freeze(datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc))
    yield
    clock.freeze(None)


@pytest.fixture
def trip():
    """A group of three with no expenses yet."""
    group = new_group("Ski trip")
    group.add_member("ana", name="Ana")
    group.add_member("ben", name="Ben")
    group.add_member("cy", name="Cy")
    return group
