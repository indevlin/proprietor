"""Records: the plain-text documents the application reads and writes.

Every record is a Markdown file with YAML frontmatter. The frontmatter is
data; the body is yours. Two keys identify a file, and both are written
explicitly so a file is self-describing wherever it ends up::

    format: 1          format version (older files say ``mdocket: 1``)
    kind: order        product | order | customer | software

Products and orders
-------------------
A **product** is a recipe: what a thing is made of, how long it takes, and
what it sells for. Products change over time as material prices move.

An **order** is one sale. Creating an order from a product **copies** the
recipe as it stands at that moment and stamps where it came from. It never
references the product live.

That distinction is not stylistic. If an order inherited from a product,
raising the price of walnut would silently rewrite every closed sale and
send customers final invoices that no longer match the quote they
accepted. An order is a record of what was agreed, so it is frozen at
creation and only ever changed deliberately.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

import yaml

from .money import Money, to_decimal
from .pricing import CostLine, Dimensions, Material, TimeEntry

FORMAT_VERSION = 1

#: Order states. A file records its own status; nothing is inferred from
#: which directory it sits in, because a synced filesystem makes moves a
#: worse carrier of state than a text field.
STATUSES = ("quote", "accepted", "building", "completed", "canceled")

STATUS_LABELS = {
    "quote": "Quote",
    "accepted": "Accepted",
    "building": "In progress",
    "completed": "Completed",
    "canceled": "Canceled",
}

#: Statuses whose orders count as revenue.
CLOSED_STATUSES = ("completed",)


class RecordError(ValueError):
    """A record cannot be read as written."""


# ---------------------------------------------------------------------------
# Frontmatter
# ---------------------------------------------------------------------------

def split_frontmatter(text: str) -> tuple[Optional[str], str]:
    """Split into ``(frontmatter, body)``; ``(None, text)`` when absent.

    Plain Markdown is not an error — a business keeps notes and READMEs
    alongside its records, and those should open, not raise.
    """
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    return parts[1], parts[2]


def read_document(path: Path) -> tuple[dict, str]:
    """Return ``(frontmatter dict, body)`` for a record file."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    raw, body = split_frontmatter(text)
    if raw is None:
        raise RecordError(f"{path.name}: no YAML frontmatter")
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise RecordError(f"{path.name}: invalid YAML — {exc}") from exc
    if not isinstance(data, dict):
        raise RecordError(f"{path.name}: frontmatter is not a mapping")

    version = data.get("format", data.get("mdocket"))
    if version is not None and int(version) > FORMAT_VERSION:
        raise RecordError(
            f"{path.name}: written by a newer version (format {version}); "
            f"this build understands format {FORMAT_VERSION}"
        )
    return data, body


def peek_kind(path: Path) -> Optional[str]:
    """The ``kind`` of a file, or None if it is not a record.

    Cheap enough to run over a whole directory: it stops reading at the
    closing fence rather than parsing the body.
    """
    try:
        with Path(path).open("r", encoding="utf-8") as fh:
            if fh.readline().rstrip("\n") != "---":
                return None
            chunk = []
            for line in fh:
                if line.rstrip("\n") == "---":
                    break
                chunk.append(line)
        data = yaml.safe_load("".join(chunk))
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return None
    if not isinstance(data, dict):
        return None
    kind = data.get("kind")
    return str(kind) if kind else None


def _yaml_safe(value: Any) -> Any:
    """Convert to something yaml.safe_dump accepts, preserving exactness."""
    if isinstance(value, Decimal):
        # Integral values write as ints so a quantity of 4 is not "4.0".
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, Money):
        return float(value.quantize())
    if isinstance(value, dict):
        return {k: _yaml_safe(v) for k, v in value.items() if v is not None}
    if isinstance(value, (list, tuple)):
        return [_yaml_safe(v) for v in value]
    if isinstance(value, (date, datetime)):
        return value
    return value


def write_document(path: Path, data: dict, body: str = "") -> Path:
    """Write a record. Frontmatter key order is preserved as given."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frontmatter = yaml.safe_dump(
        _yaml_safe(data), sort_keys=False, default_flow_style=False,
        allow_unicode=True, width=100,
    )
    # A body that was read starts with the newline that ends the fence.
    if not body.startswith("\n"):
        body = f"\n\n{body}" if body else "\n"
    path.write_text(f"---\n{frontmatter}---{body}", encoding="utf-8")
    return path


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug or "untitled"


def _require_key(mapping: dict, key: str, where: str) -> Any:
    """Fetch a required key, naming where it was missing."""
    if key not in mapping or mapping[key] is None:
        raise RecordError(f"{where}: missing required field {key!r}")
    return mapping[key]


def _describe(value: Any) -> str:
    """A plain-English name for what a YAML value turned out to be."""
    return {
        str: "a single value", int: "a number", float: "a number",
        bool: "true/false", list: "a list", dict: "a block",
        type(None): "empty",
    }.get(type(value), type(value).__name__)


def _as_mapping(value: Any, field: str) -> dict:
    """Require an indented block, and say so plainly when it is not one.

    YAML makes it easy to write ``customer: jane`` where a block was
    meant. The resulting AttributeError deep in a parser tells the user
    nothing, so every structural expectation is checked by name here.
    """
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    raise RecordError(
        f"{field}: expected an indented block, found {_describe(value)} "
        f"({value!r}).\n"
        f"  Write it as:\n"
        f"    {field.split('.')[-1]}:\n"
        f"      key: value"
    )


def _as_mappings(value: Any, field: str) -> list[dict]:
    """Require a list of blocks: ``- key: value`` entries."""
    if value is None:
        return []
    if isinstance(value, dict):
        # A single block where a list was meant is an easy slip and
        # unambiguous to interpret, so accept it.
        return [value]
    if not isinstance(value, list):
        raise RecordError(
            f"{field}: expected a list, found {_describe(value)} "
            f"({value!r}).\n"
            f"  Write it as:\n"
            f"    {field.split('.')[-1]}:\n"
            f"      - key: value"
        )
    out = []
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            raise RecordError(
                f"{field}[{index}]: expected a block, found "
                f"{_describe(entry)} ({entry!r}).\n"
                f"  Each entry needs its own fields, for example:\n"
                f"    - name: Something"
            )
        out.append(entry)
    return out


def _as_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if re.fullmatch(r"\d{8}", text):          # 20260103, the old convention
        return date(int(text[:4]), int(text[4:6]), int(text[6:]))
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise RecordError(f"not a date: {value!r}") from exc


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------

@dataclass
class Customer:
    """A customer. Stored once, snapshotted into each order."""

    id: str = ""
    name: str = ""
    email: str = ""
    phone: str = ""
    address: str = ""
    notes: str = ""
    path: Optional[Path] = None

    def display(self) -> str:
        return self.name or self.id or "(unnamed)"

    @classmethod
    def from_dict(cls, data: Any, path: Optional[Path] = None) -> "Customer":
        # `customer: jane-doe` is a natural way to reference a stored
        # record, and matches how the CLI takes --customer. Accept it
        # rather than failing on a shape the user had every reason to
        # expect would work.
        if isinstance(data, str):
            return cls(id=data.strip(), path=path)
        data = _as_mapping(data, "customer")
        return cls(
            id=str(data.get("id", "") or (path.stem if path else "")),
            name=str(data.get("name", "")),
            email=str(data.get("email", "")),
            phone=str(data.get("phone", "")),
            address=str(data.get("address", "")),
            notes=str(data.get("notes", "")),
            path=path,
        )

    @classmethod
    def load(cls, path: Path) -> "Customer":
        data, _body = read_document(path)
        return cls.from_dict(data, Path(path))

    def to_dict(self) -> dict:
        return {
            "format": FORMAT_VERSION,
            "kind": "customer",
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "address": self.address,
            "notes": self.notes,
        }

    def save(self, path: Optional[Path] = None) -> Path:
        target = Path(path or self.path)
        write_document(target, self.to_dict(), "")
        self.path = target
        return target

    def snapshot(self) -> dict:
        """The subset copied into an order at creation."""
        return {
            "id": self.id, "name": self.name, "email": self.email,
            "phone": self.phone, "address": self.address,
        }


# ---------------------------------------------------------------------------
# Line items
# ---------------------------------------------------------------------------

@dataclass
class Line:
    """One thing being sold."""

    name: str
    qty: Decimal = Decimal(1)
    #: Fixed price for the line. When set, costs and time are still
    #: recorded and costed internally but do not determine the charge.
    price: Optional[Decimal] = None
    costs: list[CostLine] = field(default_factory=list)
    time: list[TimeEntry] = field(default_factory=list)
    note: str = ""

    @classmethod
    def from_dict(cls, data: dict, where: str = "lines") -> "Line":
        name = str(data.get("name", "Item"))
        costs = []
        for index, entry in enumerate(_as_mappings(data.get("costs"),
                                                   f"{where} ({name}).costs")):
            dims_raw = _as_mapping(entry.get("dims"),
                                   f"{where} ({name}).costs[{index}].dims")
            costs.append(CostLine(
                part=str(entry.get("part", entry.get("material", "item"))),
                material=str(_require_key(entry, "material",
                                          f"{where} ({name}).costs[{index}]")),
                qty=to_decimal(entry.get("qty", 1)),
                measure=(to_decimal(entry["measure"])
                         if entry.get("measure") is not None else None),
                dims=Dimensions(
                    t=to_decimal(dims_raw["t"]) if "t" in dims_raw else None,
                    w=to_decimal(dims_raw["w"]) if "w" in dims_raw else None,
                    l=to_decimal(dims_raw["l"]) if "l" in dims_raw else None,
                ),
                note=str(entry.get("note", "")),
            ))
        times = [
            TimeEntry(
                name=str(entry.get("name", "Labor")),
                hours=to_decimal(entry.get("hours", 0)),
                rate=to_decimal(entry.get("rate", 0)),
            )
            for entry in _as_mappings(data.get("time"), f"{where} ({name}).time")
        ]
        return cls(
            name=name,
            qty=to_decimal(data.get("qty", 1)),
            price=(to_decimal(data["price"])
                   if data.get("price") is not None else None),
            costs=costs,
            time=times,
            note=str(data.get("note", "")),
        )

    def to_dict(self) -> dict:
        out: dict[str, Any] = {"name": self.name, "qty": self.qty}
        if self.price is not None:
            out["price"] = self.price
        if self.costs:
            out["costs"] = [
                {
                    k: v for k, v in {
                        "part": c.part,
                        "material": c.material,
                        "qty": c.qty,
                        "measure": c.measure,
                        "dims": ({k2: v2 for k2, v2 in
                                  {"t": c.dims.t, "w": c.dims.w, "l": c.dims.l}.items()
                                  if v2 is not None} or None),
                        "note": c.note or None,
                    }.items() if v is not None
                }
                for c in self.costs
            ]
        if self.time:
            out["time"] = [
                {"name": t.name, "hours": t.hours, "rate": t.rate}
                for t in self.time
            ]
        if self.note:
            out["note"] = self.note
        return out


def _materials_from(data: dict) -> dict[str, Material]:
    out: dict[str, Material] = {}
    for name, entry in _as_mapping(data.get("materials"), "materials").items():
        if not isinstance(entry, dict):
            raise RecordError(
                f"materials.{name}: expected an indented block, found "
                f"{_describe(entry)} ({entry!r}).\n"
                f"  Write it as:\n"
                f"    {name}:\n"
                f"      model: unit\n"
                f"      cost: 1.00"
            )
        out[name] = Material(
            name=name,
            model=str(entry.get("model", "unit")),
            unit=str(entry.get("unit", "each")),
            cost=to_decimal(entry.get("cost", 0)),
            markup=to_decimal(entry.get("markup", 1)),
            label=str(entry.get("label", "")),
            note=str(entry.get("note", "")),
        )
    return out


def _materials_to(materials: dict[str, Material]) -> dict:
    return {
        name: {
            k: v for k, v in {
                "model": m.model, "unit": m.unit, "cost": m.cost,
                "markup": m.markup, "label": m.label or None,
            }.items() if v is not None
        }
        for name, m in materials.items()
    }


# ---------------------------------------------------------------------------
# Product
# ---------------------------------------------------------------------------

@dataclass
class Product:
    """A recipe. Published to the website and copied into orders."""

    id: str = ""
    title: str = ""
    summary: str = ""
    materials: dict[str, Material] = field(default_factory=dict)
    lines: list[Line] = field(default_factory=list)
    #: Storefront fields. Never used for pricing an order.
    listing: dict = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    updated: Optional[date] = None
    #: Not shown on the website while true.
    draft: bool = False
    #: Keys this class does not model, kept so a save never drops them.
    extra: dict = field(default_factory=dict)
    body: str = ""
    path: Optional[Path] = None
    #: "item" for catalog records, "product" for the older format.
    record_kind: str = "product"

    #: Keys read into fields; anything else lands in ``extra``.
    KNOWN = ("format", "mdocket", "kind", "id", "title", "summary", "materials",
             "lines", "listing", "tags", "updated", "draft")

    @property
    def published(self) -> bool:
        """Listed on the website: has a listing and is not a draft."""
        return bool(self.listing) and not self.draft

    @classmethod
    def load(cls, path: Path) -> "Product":
        path = Path(path)
        try:
            return cls._load(path)
        except RecordError as exc:
            raise RecordError(f"{path.name}: {exc}") from exc

    @classmethod
    def _load(cls, path: Path) -> "Product":
        data, body = read_document(path)
        if data.get("kind") not in (None, "product", "item"):
            raise RecordError(f"{path.name}: kind is {data.get('kind')!r}, not 'product'")
        return cls(
            record_kind=str(data.get("kind") or "product"),
            id=str(data.get("id", "") or path.stem),
            title=str(data.get("title", path.stem.replace("-", " ").title())),
            summary=str(data.get("summary", "")),
            materials=_materials_from(data),
            lines=[
                Line.from_dict(entry, "lines")
                for entry in _as_mappings(data.get("lines"), "lines")
            ],
            listing=_as_mapping(data.get("listing"), "listing"),
            tags=[str(t) for t in (data.get("tags") or [])],
            updated=_as_date(data.get("updated")),
            draft=bool(data.get("draft", False)),
            extra={k: v for k, v in data.items() if k not in cls.KNOWN},
            body=body,
            path=path,
        )

    def to_dict(self) -> dict:
        data = {
            "format": FORMAT_VERSION,
            "kind": self.record_kind,
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "updated": self.updated or date.today(),
            "tags": self.tags,
            "listing": self.listing,
            "materials": _materials_to(self.materials),
            "lines": [line.to_dict() for line in self.lines],
        }
        if self.draft:
            data["draft"] = True
        data.update(self.extra)
        return data

    def save(self, path: Optional[Path] = None) -> Path:
        target = Path(path or self.path)
        write_document(target, self.to_dict(), self.body)
        self.path = target
        return target


# ---------------------------------------------------------------------------
# Order
# ---------------------------------------------------------------------------

@dataclass
class Payment:
    date: Optional[date] = None
    amount: Decimal = Decimal(0)
    method: str = ""
    reference: str = ""
    note: str = ""


@dataclass
class Order:
    """One sale, frozen at creation."""

    id: str = ""
    title: str = ""
    status: str = "quote"
    opened: Optional[date] = None
    due: Optional[date] = None
    closed: Optional[date] = None
    customer: Customer = field(default_factory=Customer)
    materials: dict[str, Material] = field(default_factory=dict)
    lines: list[Line] = field(default_factory=list)
    #: Order-level time that is not attributable to one line.
    time: list[TimeEntry] = field(default_factory=list)
    shipping: Decimal = Decimal(0)
    discount_amount: Decimal = Decimal(0)
    discount_percent: Decimal = Decimal(0)
    discount_code: str = ""
    tax_rate: Optional[Decimal] = None
    tax_jurisdiction: str = ""
    payments: list[Payment] = field(default_factory=list)
    #: Where this order's recipe came from, and when it was taken.
    source: dict = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)
    body: str = ""
    path: Optional[Path] = None

    # -- loading ------------------------------------------------------------

    @classmethod
    def load(cls, path: Path) -> "Order":
        path = Path(path)
        try:
            return cls._load(path)
        except RecordError as exc:
            # Prefix the filename once, at the boundary, so nested parsers
            # can stay focused on the field they know about.
            raise RecordError(f"{path.name}: {exc}") from exc

    @classmethod
    def _load(cls, path: Path) -> "Order":
        data, body = read_document(path)
        kind = data.get("kind")
        if kind not in (None, "order"):
            raise RecordError(f"{path.name}: kind is {kind!r}, not 'order'")

        status = str(data.get("status", "quote"))
        if status not in STATUSES:
            raise RecordError(
                f"{path.name}: status {status!r} is not one of "
                f"{', '.join(STATUSES)}"
            )

        discount = _as_mapping(data.get("discount"), "discount")
        tax = _as_mapping(data.get("tax"), "tax")
        source = _as_mapping(data.get("source"), "source")

        return cls(
            id=str(data.get("id", "") or path.stem),
            title=str(data.get("title", path.stem.replace("-", " ").title())),
            status=status,
            opened=_as_date(data.get("opened")),
            due=_as_date(data.get("due")),
            closed=_as_date(data.get("closed")),
            customer=Customer.from_dict(data.get("customer")),
            materials=_materials_from(data),
            lines=[
                Line.from_dict(entry, "lines")
                for entry in _as_mappings(data.get("lines"), "lines")
            ],
            time=[
                TimeEntry(str(entry.get("name", "Labor")),
                          to_decimal(entry.get("hours", 0)),
                          to_decimal(entry.get("rate", 0)))
                for entry in _as_mappings(data.get("time"), "time")
            ],
            shipping=to_decimal(data.get("shipping", 0)),
            discount_amount=to_decimal(discount.get("amount", 0)),
            discount_percent=to_decimal(discount.get("percent", 0)),
            discount_code=str(discount.get("code", "")),
            tax_rate=(to_decimal(tax["rate"]) if tax.get("rate") is not None else None),
            tax_jurisdiction=str(tax.get("jurisdiction", "")),
            payments=[
                Payment(
                    date=_as_date(entry.get("date")),
                    amount=to_decimal(entry.get("amount", 0)),
                    method=str(entry.get("method", "")),
                    reference=str(entry.get("reference", "")),
                    note=str(entry.get("note", "")),
                )
                for entry in _as_mappings(data.get("payments"), "payments")
            ],
            source=source,
            history=_as_mappings(data.get("history"), "history"),
            body=body,
            path=path,
        )

    # -- saving -------------------------------------------------------------

    def to_dict(self) -> dict:
        out: dict[str, Any] = {
            "format": FORMAT_VERSION,
            "kind": "order",
            "id": self.id,
            "title": self.title,
            "status": self.status,
            "opened": self.opened or date.today(),
        }
        if self.due:
            out["due"] = self.due
        if self.closed:
            out["closed"] = self.closed
        if self.source:
            out["source"] = self.source
        out["customer"] = {
            k: v for k, v in {
                "id": self.customer.id, "name": self.customer.name,
                "email": self.customer.email, "phone": self.customer.phone,
                "address": self.customer.address,
            }.items() if v
        }
        if self.materials:
            out["materials"] = _materials_to(self.materials)
        out["lines"] = [line.to_dict() for line in self.lines]
        if self.time:
            out["time"] = [
                {"name": t.name, "hours": t.hours, "rate": t.rate}
                for t in self.time
            ]
        if self.shipping:
            out["shipping"] = self.shipping
        if self.discount_amount or self.discount_percent:
            out["discount"] = {
                k: v for k, v in {
                    "code": self.discount_code or None,
                    "amount": self.discount_amount or None,
                    "percent": self.discount_percent or None,
                }.items() if v is not None
            }
        if self.tax_rate is not None:
            out["tax"] = {
                "rate": self.tax_rate,
                "jurisdiction": self.tax_jurisdiction,
            }
        if self.payments:
            out["payments"] = [
                {k: v for k, v in {
                    "date": p.date, "amount": p.amount, "method": p.method,
                    "reference": p.reference or None, "note": p.note or None,
                }.items() if v is not None}
                for p in self.payments
            ]
        if self.history:
            out["history"] = self.history
        return out

    def save(self, path: Optional[Path] = None) -> Path:
        target = Path(path or self.path)
        write_document(target, self.to_dict(), self.body)
        self.path = target
        return target

    # -- lifecycle ----------------------------------------------------------

    def set_status(self, status: str, note: str = "") -> None:
        """Change status and append to the order's own history.

        History lives in the file, so it travels with the record and
        survives being copied to another machine.
        """
        if status not in STATUSES:
            raise RecordError(
                f"unknown status {status!r}; expected one of {', '.join(STATUSES)}"
            )
        if status == self.status:
            return
        entry = {
            "at": datetime.now().isoformat(timespec="seconds"),
            "from": self.status,
            "to": status,
        }
        if note:
            entry["note"] = note
        self.history.append(entry)
        self.status = status
        if status in CLOSED_STATUSES and self.closed is None:
            self.closed = date.today()

    # -- creation from a product -------------------------------------------

    @classmethod
    def from_product(
        cls,
        product: Product,
        order_id: str,
        customer: Optional[Customer] = None,
        title: str = "",
    ) -> "Order":
        """Snapshot a product into a new order.

        The recipe is **copied**, not referenced. Later edits to the
        product cannot reach back and alter this order — which is the
        whole point: an accepted quote must still say what it said.
        """
        import copy

        return cls(
            id=order_id,
            title=title or product.title,
            status="quote",
            opened=date.today(),
            customer=customer or Customer(),
            materials=copy.deepcopy(product.materials),
            lines=copy.deepcopy(product.lines),
            source={
                "product": product.id,
                "snapshot": date.today().isoformat(),
            },
            body=product.body,
        )
