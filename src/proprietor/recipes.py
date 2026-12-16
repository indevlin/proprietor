"""What a catalog item costs to make, and starting an order from one.

A recipe is an item's ``materials`` and ``lines``. The catalog keeps them in the item's file
without reading them; only this application does.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from pressroom.plugins.catalog import to_number
from pressroom.plugins.catalog.model import Categories, items

from .records.models import Customer, Line, Order, Product, RecordError, slugify


def products(ws) -> list[Product]:
    """Everything in the catalog that can be sold by order."""
    cats = Categories.load(ws)
    out = []
    for it in items(ws):
        if it.kind(cats) == 'software':
            continue
        try:
            out.append(Product.load(it.path))
        except RecordError:
            continue
    return out


def page_params(data: dict) -> dict:
    """What a product's page shows of its recipe: the materials' names."""
    mats = data.get('materials') or {}
    names = [(m.get('label') if isinstance(m, dict) else None) or name for name, m in mats.items()] if isinstance(mats, dict) else []
    if not names and isinstance(data.get('product'), dict):
        names = list(data['product'].get('materials') or [])
    return {'product': {'materials': names}}


def start_order(ws, product: Optional[Product] = None, customer: Optional[Customer] = None, title: str = '', order_id: str = '') -> Order:
    """A new quote, saved. A product with no recipe becomes one line at its listed price."""
    today = date.today()
    root = ws.records('orders')
    stem = slugify(order_id or f'{today.year}-{today:%m%d}')
    path, n = root / f'{stem}.md', 2
    if order_id and path.exists():
        raise RecordError(f'{path} already exists')
    while path.exists():
        path, n = root / f'{stem}-{n}.md', n + 1
    oid = order_id or path.stem
    if product is not None:
        order = Order.from_product(product, oid, customer, title=title)
        if not order.lines:
            price = to_number(product.listing.get('price')) or to_number(product.listing.get('price_from'))
            order.lines = [Line(name=product.title, price=Decimal(str(price)) if price else None)]
    else:
        order = Order(id=oid, title=title or oid, status='quote', opened=today, customer=customer or Customer())
    if ws.profile.tax_rate is not None:
        order.tax_rate = ws.profile.tax_rate
        order.tax_jurisdiction = ws.profile.tax_jurisdiction
    order.save(path)
    return order
