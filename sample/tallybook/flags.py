"""Feature flags. Flags default to off; turn them on with enable() or TALLYBOOK_FLAGS=a,b."""
from __future__ import annotations

import os

KNOWN: set[str] = {"multi_currency"}
_on: set[str] = set(filter(None, os.environ.get("TALLYBOOK_FLAGS", "").split(",")))


def enabled(name: str) -> bool:
    return name in _on


def enable(name: str) -> None:
    _on.add(name)


def disable(name: str) -> None:
    _on.discard(name)
