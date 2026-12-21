"""The business, as the document templates read it."""

from __future__ import annotations

from pathlib import Path
from typing import Optional


class BusinessView:
    def __init__(self, ws):
        self.ws = ws
        p = ws.profile
        self.name = p.name
        self.legal_name = p.legal_name
        self.email = p.email
        self.phone = p.phone
        self.address = p.address
        self.website = p.website
        self.currency_symbol = p.currency_symbol
        self.tax_rate = p.tax_rate
        self.tax_jurisdiction = p.tax_jurisdiction
        self.provider = p.payment_provider
        self.payment_url = p.payment_url
        self.payment_note = p.payment_note
        self.terms = p.terms
        self.templates_dir = "documents/templates" if (ws.root / "documents" / "templates").is_dir() else ""
        self.css = ""
        self.logo = ""
        from indevlin.conduits.proprietor.brand import load as load_brand
        brand = load_brand(ws.brand_dir)
        if brand is not None:
            # Palette plus @font-face rules pointing at the brand's own font
            # files, so a PDF is set in the brand's type.
            target = ws.build_dir / "documents-brand.css"
            target.parent.mkdir(parents=True, exist_ok=True)
            fonts_url = (brand.folder / "fonts").resolve().as_uri() + "/"
            target.write_text(brand.fonts_css(fonts_url) + "\n" + brand.css(), encoding="utf-8")
            self.css = str(target)
            for role in ("documents", "lockup", "wordmark", "mark"):
                path = brand.logo_path(role)
                if path is not None:
                    self.logo = str(path)
                    break

    def display(self) -> str:
        return self.name

    def resolve(self, value: str) -> Optional[Path]:
        return self.ws.resolve(value) if value else None

    def workspace_path(self) -> Path:
        return self.ws.root

    def customers_path(self) -> Path:
        return self.ws.records("customers")

    def products_path(self) -> Path:
        return self.ws.records("products")

    def orders_path(self) -> Path:
        return self.ws.records("orders")

    def documents_path(self) -> Path:
        return self.ws.documents_dir

    def sections_for(self, document: str):
        return self.ws.profile.documents[document]
