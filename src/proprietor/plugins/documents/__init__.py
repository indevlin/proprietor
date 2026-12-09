"""Documents: customers, orders, and the quotes, invoices and receipts sent for them."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from .. import Panel, Plugin


def customers(ws):
    from ...records.models import Customer, peek_kind
    root = ws.records("customers")
    out = []
    for path in sorted(root.glob("*.md")) if root.is_dir() else []:
        if peek_kind(path) in (None, "customer"):
            try:
                out.append(Customer.load(path))
            except Exception:
                continue
    return out


def orders(ws):
    from ...records.models import Order, peek_kind
    root = ws.records("orders")
    out = []
    for path in sorted(root.rglob("*.md")) if root.is_dir() else []:
        if peek_kind(path) in (None, "order"):
            try:
                out.append(Order.load(path))
            except Exception:
                continue
    return out


def render(ws, order, document: str = "invoice") -> Path:
    from .business import BusinessView
    from .rendering import render_pdf
    return render_pdf(order, BusinessView(ws), document)


class DocumentsPlugin(Plugin):
    id = "documents"
    name = "Orders & invoices"
    summary = "Customers and orders, with quotes, invoices and receipts as PDFs in your brand."
    glyph = "receipt"
    requires = ("brand",)

    def initialise(self, ws) -> None:
        for kind in ("customers", "orders", "products"):
            ws.records(kind).mkdir(parents=True, exist_ok=True)
        ws.documents_dir.mkdir(parents=True, exist_ok=True)

    def add_cli(self, sub) -> None:
        p = sub.add_parser("orders", help="list orders")
        p.add_argument("--status")
        p.set_defaults(func=_cli_orders)
        c = sub.add_parser("customer", help="add a customer")
        c.add_argument("name")
        c.add_argument("--email", default="")
        c.add_argument("--phone", default="")
        c.add_argument("--address", default="")
        c.set_defaults(func=_cli_customer)
        o = sub.add_parser("order", help="start an order (a quote)")
        o.add_argument("--product")
        o.add_argument("--customer")
        o.add_argument("--title", default="")
        o.add_argument("--id")
        o.set_defaults(func=_cli_order)
        s = sub.add_parser("status", help="move an order to a new status")
        s.add_argument("order")
        s.add_argument("status")
        s.add_argument("--note", default="")
        s.set_defaults(func=_cli_status)
        r = sub.add_parser("render", help="make a PDF for an order")
        r.add_argument("order")
        r.add_argument("--document", default="invoice", choices=["quote", "invoice", "receipt", "worksheet"])
        r.set_defaults(func=_cli_render)

    def panels(self) -> list[Panel]:
        def orders_panel(ws, window):
            from ...gui.records_panel import OrdersPanel
            return OrdersPanel(ws, window)

        def customers_panel(ws, window):
            from ...gui.records_panel import CustomersPanel
            return CustomersPanel(ws, window)
        return [Panel("orders", "Orders", "receipt", orders_panel, order=40),
                Panel("customers", "Customers", "users", customers_panel, order=41)]


def _find(items, ref, label):
    for item in items:
        if item.id == ref or (item.path and item.path.stem == ref):
            return item
    raise SystemExit(f"no {label} {ref!r}")


def _cli_orders(args, ws) -> int:
    from ...records.models import STATUS_LABELS
    from ...records.totals import compute
    rows = [o for o in orders(ws) if not args.status or o.status == args.status]
    for o in rows:
        try:
            total = compute(o).grand_total.format(ws.profile.currency_symbol)
        except Exception:
            total = "?"
        print(f"{o.id:14s} {STATUS_LABELS.get(o.status, o.status):12s} {total:>12s}  {o.customer.name or '—':20s} {o.title}")
    if not rows:
        print("No orders.")
    return 0


def _cli_customer(args, ws) -> int:
    from ...records.models import Customer, slugify
    root = ws.records("customers")
    root.mkdir(parents=True, exist_ok=True)
    cid = slugify(args.name)
    target = root / f"{cid}.md"
    if target.exists():
        raise SystemExit(f"{target} already exists")
    Customer(id=cid, name=args.name, email=args.email, phone=args.phone, address=args.address).save(target)
    print(target)
    return 0


def _cli_order(args, ws) -> int:
    from ...records.models import Customer, Order, slugify
    from ..catalog import products
    customer = _find(customers(ws), args.customer, "customer") if args.customer else Customer()
    oid = args.id or f"{date.today().year}-{date.today():%m%d}"
    if args.product:
        order = Order.from_product(_find(products(ws), args.product, "product"), oid, customer, title=args.title)
    else:
        order = Order(id=oid, title=args.title or oid, status="quote", opened=date.today(), customer=customer)
    if ws.profile.tax_rate is not None:
        order.tax_rate = ws.profile.tax_rate
        order.tax_jurisdiction = ws.profile.tax_jurisdiction
    target = ws.records("orders") / f"{slugify(oid)}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise SystemExit(f"{target} already exists")
    order.save(target)
    print(target)
    return 0


def _cli_status(args, ws) -> int:
    order = _find(orders(ws), args.order, "order")
    before = order.status
    order.set_status(args.status, args.note)
    order.save()
    print(f"{order.id}: {before} -> {order.status}")
    return 0


def _cli_render(args, ws) -> int:
    order = _find(orders(ws), args.order, "order")
    print(render(ws, order, args.document))
    return 0


PLUGIN = DocumentsPlugin()
