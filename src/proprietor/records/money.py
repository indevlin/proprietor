"""Money as Decimal.

Floats cannot represent 0.10 exactly, so accumulating them produces
invoices that disagree with themselves by a cent. Every monetary value in
the application is a Decimal, rounded half-up to two places only at the point it
is displayed or totalled.

Half-up is the convention people expect on an invoice; Python's default
banker's rounding would round 0.125 to 0.12 and surprise the customer.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

CENTS = Decimal("0.01")


def to_decimal(value: Any) -> Decimal:
    """Coerce anything YAML might hand us into a Decimal, safely.

    Floats are routed through str() because Decimal(0.1) captures the
    binary approximation while Decimal("0.1") does not.
    """
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal(0)
    if isinstance(value, bool):
        raise TypeError("a boolean is not a number")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    text = str(value).strip().replace(",", "").replace("$", "")
    if not text:
        return Decimal(0)
    return Decimal(text)


@dataclass(frozen=True, order=True)
class Money:
    """An amount of money. Immutable; arithmetic returns new instances."""

    amount: Decimal = Decimal(0)

    def __init__(self, amount: Any = 0) -> None:
        object.__setattr__(self, "amount", to_decimal(amount))

    def quantize(self) -> Decimal:
        return self.amount.quantize(CENTS, rounding=ROUND_HALF_UP)

    def __add__(self, other: "Money") -> "Money":
        return Money(self.amount + other.amount)

    def __sub__(self, other: "Money") -> "Money":
        return Money(self.amount - other.amount)

    def __mul__(self, factor: Any) -> "Money":
        return Money(self.amount * to_decimal(factor))

    def __neg__(self) -> "Money":
        return Money(-self.amount)

    def __bool__(self) -> bool:
        return self.quantize() != Decimal("0.00")

    def is_positive(self) -> bool:
        return self.quantize() > 0

    def clamp_zero(self) -> "Money":
        """Never let a computed balance go negative on a document."""
        return self if self.amount > 0 else Money(0)

    def format(self, symbol: str = "$") -> str:
        value = self.quantize()
        if value < 0:
            return f"-{symbol}{-value:,.2f}"
        return f"{symbol}{value:,.2f}"

    def __str__(self) -> str:
        return self.format()


ZERO = Money(0)


def total(items) -> Money:
    """Sum an iterable of Money."""
    out = Money(0)
    for item in items:
        out = out + item
    return out
