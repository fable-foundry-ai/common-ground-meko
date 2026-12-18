"""The only place that reads the time. Tests freeze it with clock.freeze()."""
from __future__ import annotations

from datetime import datetime, timezone

_frozen: datetime | None = None


def now() -> datetime:
    """Current time, timezone-aware UTC."""
    return _frozen if _frozen is not None else datetime.now(timezone.utc)


def freeze(at: datetime | None) -> None:
    """Freeze the clock at a UTC datetime (None unfreezes)."""
    global _frozen
    _frozen = at
