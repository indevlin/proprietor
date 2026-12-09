"""Totals.

Turns an :class:`~.models.Order` into every figure a document
needs, from per-part cost up to balance due.

Two numbers matter and are kept distinct throughout:

**cost** — what the business paid. Materials at their unquoted price.
**charge** — what the customer pays. Cost after markup, plus time.

Time is treated as pure margin: an hour of your labour has no cash cost,
so it contributes to charge and not to cost. That makes the margin figure
on the internal worksheet answer the question actually being asked — how
much money is left after buying materials — rather than an accounting
abstraction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .money import Money, to_decimal, total as sum_money
from .pricing import (
    CostResult,
    Material,
    PricingError,
    TimeEntry,
    price_line,
)
from .models import Line, Order


@dataclass
class MaterialGroup:
    """Costs collapsed to one row per material, for customer documents.

    Customers are shown *what* went into a thing, not every cut part. A
    table with four legs from the same board is one line of pine.
    """

    material: str
    label: str
    cost: Money
    charge: Money
    qty: Decimal = Decimal(0)

    @property
    def margin(self) -> Money:
        return self.charge - self.cost


@dataclass
class LineTotals:
    """A priced line item."""

    name: str
    qty: Decimal
    costs: list[CostResult] = field(default_factory=list)
    groups: list[MaterialGroup] = field(default_factory=list)
    time: list[TimeEntry] = field(default_factory=list)
    fixed_price: Optional[Decimal] = None
    note: str = ""

    # Costs and time on a line describe **one** of the thing. A line for
    # fifty stickers lists the vinyl and the cutting time for a single
    # sticker; the quantity then multiplies through. Writing it the other
    # way — totals already multiplied — makes a line impossible to reuse
    # at a different quantity, which is the common case for goods.

    @property
    def unit_materials_cost(self) -> Money:
        return sum_money(c.cost for c in self.costs)

    @property
    def unit_materials_charge(self) -> Money:
        return sum_money(c.charge for c in self.costs)

    @property
    def unit_time_total(self) -> Money:
        return sum_money(t.total for t in self.time)

    @property
    def materials_cost(self) -> Money:
        return self.unit_materials_cost * self.qty

    @property
    def materials_charge(self) -> Money:
        return self.unit_materials_charge * self.qty

    @property
    def time_total(self) -> Money:
        return self.unit_time_total * self.qty

    @property
    def time_hours(self) -> Decimal:
        return sum((t.hours for t in self.time), Decimal(0)) * self.qty

    @property
    def charge(self) -> Money:
        """What the customer pays for this line."""
        if self.fixed_price is not None:
            return Money(self.fixed_price) * self.qty
        return self.materials_charge + self.time_total

    @property
    def unit_price(self) -> Money:
        if self.qty and self.qty != 0:
            return Money(self.charge.amount / self.qty)
        return self.charge

    @property
    def margin(self) -> Money:
        return self.charge - self.materials_cost

    @property
    def is_fixed(self) -> bool:
        return self.fixed_price is not None


@dataclass
class Totals:
    """Every figure the templates need."""

    lines: list[LineTotals] = field(default_factory=list)
    groups: list[MaterialGroup] = field(default_factory=list)
    order_time: list[TimeEntry] = field(default_factory=list)

    materials_cost: Money = Money(0)
    materials_charge: Money = Money(0)
    time_total: Money = Money(0)
    lines_total: Money = Money(0)
    shipping: Money = Money(0)

    subtotal: Money = Money(0)
    discount: Money = Money(0)
    discounted: Money = Money(0)
    tax: Money = Money(0)
    grand_total: Money = Money(0)

    paid: Money = Money(0)
    balance: Money = Money(0)

    @property
    def margin(self) -> Money:
        """Grand total less what the materials actually cost."""
        return self.grand_total - self.materials_cost

    @property
    def margin_percent(self) -> Decimal:
        if not self.grand_total.amount:
            return Decimal(0)
        return (self.margin.amount / self.grand_total.amount) * 100

    @property
    def total_hours(self) -> Decimal:
        from_lines = sum((l.time_hours for l in self.lines), Decimal(0))
        return from_lines + sum((t.hours for t in self.order_time), Decimal(0))

    @property
    def effective_hourly(self) -> Money:
        """Margin per hour worked — the number that says whether the job
        was worth taking."""
        hours = self.total_hours
        if not hours:
            return Money(0)
        return Money(self.margin.amount / hours)


def _group(costs: list[CostResult],
           multiplier: Decimal = Decimal(1)) -> list[MaterialGroup]:
    """Collapse cost results to one row per material.

    ``multiplier`` is the line quantity, so a grouped row shows what the
    customer is actually charged rather than a per-unit figure.
    """
    groups: dict[str, MaterialGroup] = {}
    for result in costs:
        group = groups.get(result.material)
        if group is None:
            group = MaterialGroup(
                material=result.material, label=result.material_label,
                cost=Money(0), charge=Money(0),
            )
            groups[result.material] = group
        group.cost = group.cost + result.cost * multiplier
        group.charge = group.charge + result.charge * multiplier
        group.qty += result.qty * multiplier
    return list(groups.values())


def _merge_groups(lines: list[LineTotals]) -> list[MaterialGroup]:
    """Project-wide material rows, summed from the per-line groups so the
    line quantities are already accounted for."""
    merged: dict[str, MaterialGroup] = {}
    for line in lines:
        for group in line.groups:
            existing = merged.get(group.material)
            if existing is None:
                merged[group.material] = MaterialGroup(
                    material=group.material, label=group.label,
                    cost=group.cost, charge=group.charge, qty=group.qty,
                )
            else:
                existing.cost = existing.cost + group.cost
                existing.charge = existing.charge + group.charge
                existing.qty += group.qty
    return list(merged.values())


def _price_line(line: Line, materials: dict[str, Material]) -> LineTotals:
    results: list[CostResult] = []
    for cost in line.costs:
        material = materials.get(cost.material)
        if material is None:
            available = ", ".join(sorted(materials)) or "(none defined)"
            raise PricingError(
                f"line {line.name!r}, part {cost.part!r}: material "
                f"{cost.material!r} is not defined. Available: {available}"
            )
        results.append(price_line(cost, material))

    return LineTotals(
        name=line.name,
        qty=line.qty,
        costs=results,
        groups=_group(results, to_decimal(line.qty)),
        time=list(line.time),
        fixed_price=line.price,
        note=line.note,
    )


def compute(order: Order) -> Totals:
    """Compute every total for an order."""
    lines = [_price_line(line, order.materials) for line in order.lines]

    all_costs = [c for line in lines for c in line.costs]
    materials_cost = sum_money(l.materials_cost for l in lines)
    materials_charge = sum_money(l.materials_charge for l in lines)

    line_time = sum_money(l.time_total for l in lines)
    order_time = sum_money(t.total for t in order.time)

    lines_total = sum_money(l.charge for l in lines)
    shipping = Money(order.shipping)

    subtotal = lines_total + order_time + shipping

    # A flat discount wins over a percentage when both are present, so a
    # negotiated number is never silently overridden by a stale percent.
    if order.discount_amount:
        discount = Money(order.discount_amount)
    elif order.discount_percent:
        discount = Money(subtotal.amount * order.discount_percent / Decimal(100))
    else:
        discount = Money(0)

    discounted = (subtotal - discount).clamp_zero()

    tax = (
        Money(discounted.amount * order.tax_rate)
        if order.tax_rate is not None else Money(0)
    )

    grand_total = discounted + tax
    paid = sum_money(Money(p.amount) for p in order.payments)

    return Totals(
        lines=lines,
        groups=_merge_groups(lines),
        order_time=list(order.time),
        materials_cost=materials_cost,
        materials_charge=materials_charge,
        time_total=line_time + order_time,
        lines_total=lines_total,
        shipping=shipping,
        subtotal=subtotal,
        discount=discount,
        discounted=discounted,
        tax=tax,
        grand_total=grand_total,
        paid=paid,
        balance=(grand_total - paid).clamp_zero(),
    )
