"""Pricing models.

The one design problem this module exists to solve: a woodshop buys lumber
by the board foot, a 3D printer shop buys filament by the gram, a sticker
shop buys vinyl by the square inch, and a software shop sells nothing
physical at all. Hard-coding any one of those makes the tool useless to
the others.

Every cost is therefore expressed the same way::

    cost = billable_quantity x unit_cost x markup

What differs between trades is only how ``billable_quantity`` is derived
from what you measured. That derivation is the *pricing model*:

===========  ==========================================  ===================
model        billable quantity                           typical unit
===========  ==========================================  ===================
``unit``     the count itself                            each
``weight``   the measured weight                         gram, ounce
``length``   the measured length                         inch, foot, metre
``area``     ``w x l`` from dimensions, or measured      sq inch, sq foot
``volume``   ``t x w x l`` from dimensions, or measured  board foot, cu inch
``time``     hours                                       hour
``flat``     always 1                                    each
===========  ==========================================  ===================

Board feet are not a special case in the code — a board foot is a volume
expressed in a particular unit, and the conversion lives in the unit
table rather than in the pricing logic.

Money is Decimal throughout. Floats are wrong for money, and an invoice
that disagrees with itself by a cent is worse than one that is slow.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .money import Money, to_decimal

#: Pricing model identifiers accepted in a material definition.
MODELS = ("unit", "weight", "length", "area", "volume", "time", "flat")

#: How many of a base unit each named unit represents. The base for each
#: model is: weight -> gram, length -> inch, area -> square inch,
#: volume -> cubic inch, time -> hour.
#:
#: A material's ``unit`` names what its ``cost`` is quoted in. Measured
#: dimensions are always in the document's own units (inches by default),
#: converted here to whatever the price is quoted in.
UNITS: dict[str, dict[str, Decimal]] = {
    "weight": {
        "gram": Decimal(1),
        "g": Decimal(1),
        "kilogram": Decimal(1000),
        "kg": Decimal(1000),
        "ounce": Decimal("28.3495"),
        "oz": Decimal("28.3495"),
        "pound": Decimal("453.592"),
        "lb": Decimal("453.592"),
    },
    "length": {
        "inch": Decimal(1),
        "in": Decimal(1),
        "foot": Decimal(12),
        "ft": Decimal(12),
        "yard": Decimal(36),
        "metre": Decimal("39.3701"),
        "meter": Decimal("39.3701"),
        "m": Decimal("39.3701"),
        "millimetre": Decimal("0.0393701"),
        "mm": Decimal("0.0393701"),
    },
    "area": {
        "sq_inch": Decimal(1),
        "sq_in": Decimal(1),
        "sq_foot": Decimal(144),
        "sq_ft": Decimal(144),
        "sheet": Decimal(1),          # a sheet is priced whole; see below
    },
    "volume": {
        "cu_inch": Decimal(1),
        "cu_in": Decimal(1),
        # 1 board foot = 144 cubic inches. This is the only place the
        # woodworking convention appears.
        "board_foot": Decimal(144),
        "bf": Decimal(144),
        "cu_foot": Decimal(1728),
    },
    "time": {
        "hour": Decimal(1),
        "hr": Decimal(1),
        "h": Decimal(1),
        "minute": Decimal(1) / Decimal(60),
        "min": Decimal(1) / Decimal(60),
        "day": Decimal(8),            # a working day, not 24 hours
    },
    "unit": {"each": Decimal(1), "ea": Decimal(1)},
    "flat": {"each": Decimal(1), "ea": Decimal(1)},
}


class PricingError(ValueError):
    """A cost line cannot be priced as written."""


@dataclass(frozen=True)
class Material:
    """A priced input: what it costs, how it is measured, and the markup."""

    name: str
    model: str = "unit"
    unit: str = "each"
    cost: Decimal = Decimal(0)      # per `unit`, before markup
    markup: Decimal = Decimal(1)    # multiplier: 1.4 is a 40% markup
    label: str = ""                 # display name, defaults to a title-cased key
    note: str = ""

    def display(self) -> str:
        return self.label or self.name.replace("_", " ").replace("-", " ").title()

    def validate(self) -> None:
        if self.model not in MODELS:
            raise PricingError(
                f"material {self.name!r}: unknown model {self.model!r}; "
                f"expected one of {', '.join(MODELS)}"
            )
        table = UNITS.get(self.model, {})
        if self.unit not in table:
            raise PricingError(
                f"material {self.name!r}: unit {self.unit!r} is not valid for "
                f"the {self.model} model; expected one of "
                f"{', '.join(sorted(table))}"
            )


@dataclass(frozen=True)
class Dimensions:
    """Measured dimensions, in the document's length unit."""

    t: Optional[Decimal] = None
    w: Optional[Decimal] = None
    l: Optional[Decimal] = None

    def area(self) -> Decimal:
        if self.w is None or self.l is None:
            raise PricingError("area pricing needs both w and l")
        return self.w * self.l

    def volume(self) -> Decimal:
        if self.t is None or self.w is None or self.l is None:
            raise PricingError("volume pricing needs t, w and l")
        return self.t * self.w * self.l

    def length(self) -> Decimal:
        if self.l is None:
            raise PricingError("length pricing needs l")
        return self.l

    def is_empty(self) -> bool:
        return self.t is None and self.w is None and self.l is None


@dataclass
class CostLine:
    """One input consumed by a line item."""

    part: str
    material: str
    qty: Decimal = Decimal(1)
    #: A direct measurement, when dimensions do not apply: grams of
    #: filament, hours of machine time, square inches of vinyl.
    measure: Optional[Decimal] = None
    dims: Dimensions = field(default_factory=Dimensions)
    note: str = ""


@dataclass(frozen=True)
class CostResult:
    """A priced cost line."""

    part: str
    material: str
    material_label: str
    model: str
    qty: Decimal
    measured: Decimal          # per unit, in the model's base unit
    billable: Decimal          # per unit, in the material's own unit
    unit_cost: Money
    markup: Decimal
    cost: Money                # true cost, all units
    charge: Money              # after markup, all units

    @property
    def margin(self) -> Money:
        return self.charge - self.cost


def _base_measure(line: CostLine, material: Material) -> Decimal:
    """Measurement for one unit, in the model's base unit."""
    model = material.model

    if model == "flat":
        return Decimal(1)
    if model == "unit":
        return Decimal(1)

    if line.measure is not None:
        return to_decimal(line.measure)

    if model == "area":
        return line.dims.area()
    if model == "volume":
        return line.dims.volume()
    if model == "length":
        return line.dims.length()

    # weight and time have no dimensional fallback: there is no way to
    # infer grams or hours from t/w/l, so say so plainly.
    raise PricingError(
        f"{line.part!r}: the {model} model needs a 'measure' value "
        f"(for example the number of "
        f"{'grams' if model == 'weight' else 'hours'})"
    )


def price_line(line: CostLine, material: Material) -> CostResult:
    """Price one cost line against its material definition."""
    material.validate()

    measured = _base_measure(line, material)
    per_unit_in_material_unit = measured / UNITS[material.model][material.unit]

    qty = to_decimal(line.qty)
    billable_total = per_unit_in_material_unit * qty

    cost = Money(billable_total * material.cost)
    charge = Money(cost.amount * material.markup)

    return CostResult(
        part=line.part,
        material=material.name,
        material_label=material.display(),
        model=material.model,
        qty=qty,
        measured=measured,
        billable=per_unit_in_material_unit,
        unit_cost=Money(material.cost),
        markup=material.markup,
        cost=cost,
        charge=charge,
    )


@dataclass
class TimeEntry:
    """Billable time. A business names its own categories."""

    name: str
    hours: Decimal = Decimal(0)
    rate: Decimal = Decimal(0)

    @property
    def total(self) -> Money:
        return Money(to_decimal(self.hours) * to_decimal(self.rate))

    def is_billable(self) -> bool:
        return self.hours > 0 and self.rate > 0
