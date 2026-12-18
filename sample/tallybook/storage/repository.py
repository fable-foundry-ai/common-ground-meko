"""Repository protocol and the JSON-file implementation."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Protocol

from tallybook.errors import NotFound
from tallybook.models import Expense, Group, Member
from tallybook.money import Money


class Repository(Protocol):
    def save(self, group: Group) -> None: ...
    def load(self, group_id: str) -> Group: ...


class JsonFileRepository:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, group: Group) -> None:
        data = {
            "id": group.id, "name": group.name, "currency": group.currency,
            "members": [{"id": m.id, "name": m.name} for m in group.members.values()],
            "expenses": [{"id": e.id, "payer_id": e.payer_id, "cents": e.amount.cents,
                          "participant_ids": list(e.participant_ids), "description": e.description,
                          "created_at": e.created_at.isoformat()} for e in group.expenses],
        }
        (self.root / f"{group.id}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")

    def load(self, group_id: str) -> Group:
        path = self.root / f"{group_id}.json"
        if not path.exists():
            raise NotFound(f"group {group_id}")
        data = json.loads(path.read_text(encoding="utf-8"))
        group = Group(id=data["id"], name=data["name"], currency=data["currency"])
        for m in data["members"]:
            group.members[m["id"]] = Member(m["id"], m["name"])
        for e in data["expenses"]:
            group.expenses.append(Expense(e["id"], e["payer_id"], Money(e["cents"], group.currency),
                                          tuple(e["participant_ids"]), e["description"],
                                          datetime.fromisoformat(e["created_at"])))
        return group
