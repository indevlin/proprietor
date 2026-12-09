"""Rendering: order + business -> HTML -> PDF.

Templates are found on the filesystem relative to this module, never
through package metadata. An installed copy shadowing a source checkout
is a real failure mode, and resolving from ``__file__`` finds the
templates sitting beside the code that is actually running.

A business may supply its own template directory, which takes precedence
per-file, so overriding one document does not mean forking all of them.
"""

from __future__ import annotations

import base64
import mimetypes
import sys
from dataclasses import replace
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

from jinja2 import ChoiceLoader, Environment, FileSystemLoader

from ...workspace import DOCUMENT_LABELS, DOCUMENTS
from ...records.money import Money, to_decimal
from ...records.models import STATUS_LABELS, Order
from ...records.totals import Totals, compute
from .business import BusinessView as Business


class RenderError(RuntimeError):
    """A document could not be produced."""


# ---------------------------------------------------------------------------
# Locating templates
# ---------------------------------------------------------------------------

def _candidates() -> list[Path]:
    here = Path(__file__).resolve().parent
    found = [here / "doc_templates"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        from ...identity import SLUG
        found.append(Path(meipass) / SLUG / "plugins" / "documents" / "doc_templates")
    return found


@lru_cache(maxsize=1)
def templates_dir() -> Path:
    for candidate in _candidates():
        if (candidate / "document.css").is_file():
            return candidate
    searched = "\n  ".join(str(c) for c in _candidates())
    raise RenderError(
        "the document templates are missing. Searched:\n  "
        f"{searched}"
    )


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------

def load_css(business: Business) -> str:
    """Bundled styles, then the business's own overrides."""
    css = (templates_dir() / "document.css").read_text(encoding="utf-8")
    override = business.resolve(business.css)
    if override is not None and override.is_file():
        css += "\n\n/* === Business branding === */\n"
        css += override.read_text(encoding="utf-8")
    return css


def load_logo(business: Business) -> str:
    """The logo as a data URI, so a PDF stays self-contained."""
    path = business.resolve(business.logo)
    if path is None or not path.is_file():
        return ""
    mime, _ = mimetypes.guess_type(str(path))
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime or 'image/png'};base64,{encoded}"


def _resolve_customer(customer_id: str, business: Business):
    """Look up a stored customer record by id, or return None.

    Only used when an order names a customer without spelling out their
    details. A stored record is never merged into an order that already
    carries its own snapshot — that snapshot is the record of who was
    billed, and correcting an address today must not rewrite it.
    """
    from ...records.models import Customer

    directory = business.customers_path()
    if directory is None or not directory.is_dir():
        return None
    direct = directory / f"{customer_id}.md"
    if direct.is_file():
        try:
            return Customer.load(direct)
        except Exception:
            return None
    for path in sorted(directory.glob("*.md")):
        try:
            record = Customer.load(path)
        except Exception:
            continue
        if record.id == customer_id:
            return record
    return None


# ---------------------------------------------------------------------------
# Jinja environment
# ---------------------------------------------------------------------------

def _format_money(value, symbol: str = "$") -> str:
    if isinstance(value, Money):
        return value.format(symbol)
    return Money(value).format(symbol)


def _format_number(value, places: int = 2) -> str:
    """Numbers without trailing zero noise: 4 not 4.00, 0.656 not 0.66."""
    number = to_decimal(value)
    if number == number.to_integral_value():
        return str(int(number))
    quantized = number.quantize(Decimal(1).scaleb(-places))
    return str(quantized.normalize())


def make_environment(business: Business) -> Environment:
    loaders = []
    custom = business.resolve(business.templates_dir)
    if custom is not None and custom.is_dir():
        loaders.append(FileSystemLoader(str(custom)))
    loaders.append(FileSystemLoader(str(templates_dir())))

    env = Environment(loader=ChoiceLoader(loaders), autoescape=True)
    env.filters["money"] = _format_money
    env.filters["number"] = _format_number
    return env


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_html(
    order: Order,
    business: Business,
    document: str = "invoice",
    totals: Optional[Totals] = None,
) -> str:
    """Render one document to an HTML string."""
    if document not in DOCUMENTS:
        raise RenderError(
            f"unknown document {document!r}; expected one of "
            f"{', '.join(DOCUMENTS)}"
        )

    computed = totals if totals is not None else compute(order)

    # An order may name a customer instead of repeating their details.
    # Resolve it for display only; the record on disk is left as written.
    if order.customer.id and not order.customer.name:
        resolved = _resolve_customer(order.customer.id, business)
        if resolved is not None:
            order = replace(order, customer=resolved)

    env = make_environment(business)
    template = env.get_template(f"{document}.html.j2")

    def unit_of(material_name: str) -> str:
        material = order.materials.get(material_name)
        return material.unit.replace("_", " ") if material else ""

    # A quantity column is noise when every line is a one-off commission
    # and essential when the order is twelve stickers and three magnets.
    show_qty = any(line.qty != 1 for line in computed.lines)

    return template.render(
        order=order,
        totals=computed,
        business=business,
        sections=business.sections_for(document),
        document=document,
        title=DOCUMENT_LABELS.get(document, document.title()),
        status_label=STATUS_LABELS.get(order.status, order.status),
        css=load_css(business),
        logo_uri=load_logo(business),
        cur=business.currency_symbol,
        show_qty=show_qty,
        unit_of=unit_of,
    )


def output_path(
    order: Order, business: Business, document: str, directory: Optional[Path] = None
) -> Path:
    """Where a rendered document is written."""
    base = Path(directory) if directory else business.documents_path()
    if base is None:
        raise RenderError(
            "this workspace has no documents folder"
        )
    year = (order.opened.year if order.opened else "undated")
    return base / str(year) / f"{order.id}-{document}.pdf"


def render_pdf(
    order: Order,
    business: Business,
    document: str = "invoice",
    directory: Optional[Path] = None,
    totals: Optional[Totals] = None,
) -> Path:
    """Render a document to PDF. Returns the path written."""
    from weasyprint import HTML  # deferred: heavy native dependencies

    html = render_html(order, business, document, totals)
    target = output_path(order, business, document, directory)
    target.parent.mkdir(parents=True, exist_ok=True)

    root = business.workspace_path()
    HTML(string=html, base_url=str(root) if root else ".").write_pdf(str(target))
    return target
