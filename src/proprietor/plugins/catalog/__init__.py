"""Catalog: products for sale, listed on the website straight from their records.

A product record (records/products/<id>.md) is a recipe with costs. Only
what is named in LISTING_KEYS crosses to the website; materials appear by
name only, never with costs. The templates name each field they show, so
nothing reaches a page by simply existing in a record.
"""

from __future__ import annotations

from datetime import datetime

from .. import HomeBlock, Panel, Plugin
from ...site.content import Page

LISTING_KEYS = ("featured", "category", "sku", "blurb", "price", "price_from", "price_note",
                "stock", "sold_out", "lead_time", "dimensions", "finish", "weight",
                "shipping", "images", "order_url")


def to_number(value):
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace("$", "").replace(",", "").strip()
    try:
        return float(text)
    except ValueError:
        return None


def products(ws):
    from ...records.models import Product, RecordError, peek_kind
    root = ws.records("products")
    out = []
    if not root.is_dir():
        return out
    for path in sorted(root.rglob("*.md")):
        if peek_kind(path) not in (None, "product"):
            continue
        try:
            out.append(Product.load(path))
        except RecordError:
            continue
    return out


def page_for(product) -> Page:
    listing = {k: product.listing[k] for k in LISTING_KEYS if k in product.listing}
    for key in ("price", "price_from"):
        if key in listing:
            listing[key] = to_number(listing[key])
    params = {
        "title": product.title,
        "summary": product.summary,
        "tags": list(product.tags),
        "listing": listing,
        "product": {"materials": [m.label or name for name, m in product.materials.items()]
                    or list((product.extra.get("product") or {}).get("materials") or [])},
    }
    for key in ("categories", "date", "weight", "description", "aliases"):
        if key in product.extra:
            params[key] = product.extra[key]
    if "date" not in params and product.updated:
        params["date"] = datetime(product.updated.year, product.updated.month, product.updated.day)
    return Page(kind="page", path=f"/catalog/{product.id}/", params=params, body=product.body,
                source=product.path, section="catalog", origin="catalog")


class CatalogPlugin(Plugin):
    id = "catalog"
    name = "Catalog"
    summary = "Products with recipes and prices, listed on your website."
    glyph = "store"
    requires = ("site",)

    def initialise(self, ws) -> None:
        ws.records("products").mkdir(parents=True, exist_ok=True)
        idx = ws.site_dir / "content" / "catalog" / "_index.md"
        if not idx.exists():
            idx.parent.mkdir(parents=True, exist_ok=True)
            idx.write_text("---\ntitle: Catalog\n---\n", encoding="utf-8")

    def site_pages(self, ws, site) -> list:
        return [page_for(p) for p in products(ws) if p.published or (site.preview and p.listing)]

    def site_helpers(self, builder) -> dict:
        def featured(pages):
            pages = [p for p in pages if p.kind == "page"]
            f = [p for p in pages if (p.params.get("listing") or {}).get("featured")]
            return (f or pages)[:3]

        def groups(pages):
            out: dict[str, list] = {}
            other = []
            for p in pages:
                cat = (p.params.get("listing") or {}).get("category")
                (out.setdefault(str(cat), []) if cat else other).append(p)
            result = sorted(out.items(), key=lambda kv: kv[0].lower())
            if other:
                result.append(("Other" if result else "", other))
            return result
        return {"catalog_featured": featured, "catalog_groups": groups}

    def home_blocks(self) -> list[HomeBlock]:
        return [HomeBlock("catalog_featured", "Featured products", "Catalog buttons and three featured products.")]

    def panels(self) -> list[Panel]:
        def factory(ws, window):
            from ...gui.records_panel import ProductsPanel
            return ProductsPanel(ws, window)
        return [Panel("products", "Products", "store", factory, order=31)]

    def checks(self, ws) -> list[str]:
        out = []
        for p in products(ws):
            if p.published and not (p.listing.get("price") or p.listing.get("price_from")):
                out.append(f"{p.id}: listed without a price (shows 'Price on request')")
        return out


PLUGIN = CatalogPlugin()
