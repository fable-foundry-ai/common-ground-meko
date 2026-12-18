"""Groups, members and expenses."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from tallybook import clock, ids
from tallybook.errors import DuplicateMember, UnknownMember
from tallybook.money import Money


@dataclass
class Member:
    id: str
    name: str


@dataclass
class Expense:
    id: str
    payer_id: str
    amount: Money
    participant_ids: tuple[str, ...]
    description: str
    created_at: datetime


@dataclass
class Group:
    id: str
    name: str
    currency: str = "EUR"
    members: dict[str, Member] = field(default_factory=dict)
    expenses: list[Expense] = field(default_factory=list)

    def add_member(self, member_id: str, *, name: str) -> Member:
        if member_id in self.members:
            raise DuplicateMember(f"{member_id} is already in group {self.id}")
        member = Member(member_id, name)
        self.members[member_id] = member
        return member

    def member(self, member_id: str) -> Member:
        try:
            return self.members[member_id]
        except KeyError:
            raise UnknownMember(f"{member_id} is not in group {self.id}") from None


def new_group(name: str, *, currency: str = "EUR") -> Group:
    return Group(id=ids.new_id("grp"), name=name, currency=currency)


def stamp() -> datetime:
    return clock.now()
