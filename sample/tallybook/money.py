"""Money as integer cents. Never use floats for money."""
from __future__ import annotations

from dataclasses import dataclass

from tallybook.errors import InvalidAmount


@dataclass(frozen=True, order=True)
class Money:
    cents: int
    currency: str = "EUR"

    def __post_init__(self) -> None:
        if not isinstance(self.cents, int) or isinstance(self.cents, bool):
            raise InvalidAmount(f"cents must be an int, got {type(self.cents).__name__}")

    @classmethod
    def parse(cls, text: str, currency: str = "EUR") -> "Money":
        """Parse '12.34' or '12' into Money without going through float."""
        text = text.strip()
        negative = text.startswith("-")
        whole, _, frac = text.lstrip("+-").partition(".")
        if not whole.isdigit() or (frac and (not frac.isdigit() or len(frac) > 2)):
            raise InvalidAmount(f"not an amount: {text!r}")
        cents = int(whole) * 100 + int(frac.ljust(2, "0") or 0)
        return cls(-cents if negative else cents, currency)

    def __add__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.cents + other.cents, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.cents - other.cents, self.currency)

    def __neg__(self) -> "Money":
        return Money(-self.cents, self.currency)

    def _same(self, other: "Money") -> None:
        if other.currency != self.currency:
            raise InvalidAmount(f"currency mismatch: {self.currency} vs {other.currency}")

    def __str__(self) -> str:
        sign = "-" if self.cents < 0 else ""
        return f"{sign}{abs(self.cents) // 100}.{abs(self.cents) % 100:02d} {self.currency}"


def split_evenly(total: Money, member_ids: list[str]) -> dict[str, Money]:
    """Split total between members. ADR-002: leftover cents go to the first ids in sorted order."""
    if not member_ids:
        raise InvalidAmount("cannot split between zero members")
    ordered = sorted(member_ids)
    share, leftover = divmod(total.cents, len(ordered))
    return {mid: Money(share + (1 if i < leftover else 0), total.currency) for i, mid in enumerate(ordered)}
