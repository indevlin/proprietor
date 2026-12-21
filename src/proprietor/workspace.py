"""A workspace: one business (or one person's brand) on disk.

Any folder holding a ``business.toml`` is a workspace. Everything else in
it sits at a fixed place, so every business looks the same:

    business.toml      who it is, how it bills, which features are on
    brand/             brand.toml, logo/, fonts/
    records/
      customers/       one file per customer
      catalog/         catalog items (catalog.toml beside it lists the categories)
      software/        software titles; published to the site
      orders/          one file per sale
    site/              site.toml, content/, static/, templates/: a Pressroom site
    documents/         generated PDFs, by year
    build/             scratch: previews, image cache (not kept)
    dist/              finished output: dist/site is what gets published

Folders a feature does not use are simply absent.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Optional

from indevlin.conduits.common.toml import dumps
from indevlin.conduits.pressroom.site import SITE_FILE, MenuItem, Owner, SiteConfig

from .records.money import to_decimal

WORKSPACE_FILE = "business.toml"

DOCUMENTS = ("quote", "invoice", "receipt", "worksheet")

DOCUMENT_LABELS = {
    "quote": "Quote",
    "invoice": "Invoice",
    "receipt": "Receipt",
    "worksheet": "Worksheet (internal)",
}


@dataclass
class Sections:
    """Which information categories a document shows."""

    materials: bool = False
    material_costs: bool = False
    parts: bool = False
    unit_costs: bool = False
    time_detail: bool = False
    payments: bool = False
    balance: bool = True
    pay_links: bool = False
    margin: bool = False


DEFAULT_SECTIONS = {
    "quote": Sections(materials=True),
    "invoice": Sections(materials=True, payments=True, balance=True, pay_links=True),
    "receipt": Sections(payments=True, balance=True),
    "worksheet": Sections(materials=True, material_costs=True, parts=True,
                          unit_costs=True, time_detail=True, payments=True,
                          balance=True, margin=True),
}


class WorkspaceError(ValueError):
    pass


@dataclass
class Profile:
    """The contents of business.toml."""

    name: str = ""
    legal_name: str = ""
    kind: str = "business"          # business | personal
    email: str = ""
    phone: str = ""
    address: str = ""
    hours: str = ""
    website: str = ""
    currency_symbol: str = "$"
    social: dict[str, str] = field(default_factory=dict)
    plugins: list[str] = field(default_factory=list)
    tax_rate: Optional[Decimal] = None
    tax_jurisdiction: str = ""
    payment_provider: str = ""
    payment_url: str = ""
    payment_note: str = ""
    terms: str = ""
    documents: dict[str, Sections] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for d in DOCUMENTS:
            self.documents.setdefault(d, Sections(**vars(DEFAULT_SECTIONS[d])))

    def display(self) -> str:
        return self.name or "(unnamed)"

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        biz = data.get("business", {})
        tax = data.get("tax", {})
        pay = data.get("payment", {})
        docs = data.get("documents", {})
        plugins = data.get("plugins", {})
        return cls(
            name=str(biz.get("name", "")),
            legal_name=str(biz.get("legal_name", biz.get("legalName", ""))),
            kind=str(biz.get("kind", "business")),
            email=str(biz.get("email", "")),
            phone=str(biz.get("phone", "")),
            address=str(biz.get("address", "")),
            hours=str(biz.get("hours", "")),
            website=str(biz.get("website", "")),
            currency_symbol=str(biz.get("currency_symbol", biz.get("currencySymbol", "$"))),
            social={str(k): str(v) for k, v in data.get("social", {}).items() if v},
            plugins=list(dict.fromkeys("catalog" if str(p) == "software" else str(p)
                                       for p in plugins.get("enabled", []))),
            tax_rate=to_decimal(tax["rate"]) if tax.get("rate") is not None else None,
            tax_jurisdiction=str(tax.get("jurisdiction", "")),
            payment_provider=str(pay.get("provider", "")),
            payment_url=str(pay.get("url", "")),
            payment_note=str(pay.get("note", "")),
            terms=str(pay.get("terms", "")),
            documents={d: Sections(**{k: bool(v) for k, v in docs.get(d, {}).items()
                                      if k in Sections.__dataclass_fields__})
                       if d in docs else Sections(**vars(DEFAULT_SECTIONS[d]))
                       for d in DOCUMENTS},
        )

    def to_dict(self) -> dict:
        data: dict = {
            "business": {
                "name": self.name, "legal_name": self.legal_name, "kind": self.kind,
                "email": self.email, "phone": self.phone, "address": self.address,
                "hours": self.hours, "website": self.website,
                "currency_symbol": self.currency_symbol,
            },
            "plugins": {"enabled": list(self.plugins)},
        }
        if self.social:
            data["social"] = dict(self.social)
        if "documents" in self.plugins:
            tax = {"jurisdiction": self.tax_jurisdiction}
            if self.tax_rate is not None:
                tax = {"rate": float(self.tax_rate), **tax}
            data["tax"] = tax
            data["payment"] = {"provider": self.payment_provider, "url": self.payment_url,
                               "note": self.payment_note, "terms": self.terms}
            data["documents"] = {d: vars(self.documents[d]) for d in DOCUMENTS}
        return data


@dataclass
class Workspace:
    root: Path
    profile: Profile

    # -- paths --------------------------------------------------------------

    @property
    def config_path(self) -> Path:
        return self.root / WORKSPACE_FILE

    @property
    def brand_dir(self) -> Path:
        """site.toml brand can point at another business's, as it can for any site."""
        return (self.root / Path(self.config().brand or "brand").expanduser()).resolve()

    @property
    def records_dir(self) -> Path:
        return self.root / "records"

    def records(self, kind: str) -> Path:
        """records/customers, records/catalog, records/orders."""
        return self.records_dir / kind

    @property
    def site_dir(self) -> Path:
        return self.root / "site"

    @property
    def documents_dir(self) -> Path:
        return self.root / "documents"

    @property
    def build_dir(self) -> Path:
        return self.root / "build"

    @property
    def dist_dir(self) -> Path:
        return self.root / "dist"

    def resolve(self, value: str) -> Path:
        path = Path(value).expanduser()
        return path if path.is_absolute() else self.root / path

    # -- identity -----------------------------------------------------------

    @property
    def key(self) -> str:
        return self.root.name

    def display(self) -> str:
        return self.profile.display()

    def enabled(self, plugin_id: str) -> bool:
        from .plugins import ALWAYS
        return plugin_id in ALWAYS or plugin_id in self.profile.plugins

    def plugins(self):
        from .plugins import registry
        return registry().for_workspace(self)

    # -- the website, which Pressroom builds -----------------------------------

    @property
    def has_site(self) -> bool:
        return self.enabled("site")

    def config(self) -> SiteConfig:
        path = self.site_dir / SITE_FILE
        if path.is_file():
            return SiteConfig.load(path)
        return SiteConfig(title=self.profile.name, base_url=self.profile.website or "/", path=path)

    def start_site(self) -> SiteConfig:
        """site.toml, made when there is none, and kept in step with this business."""
        cfg = self.config()
        if not cfg.path.is_file():
            cfg.base_url = self.profile.website or "https://example.com/"
            cfg.menu = [MenuItem("Home", "/"), MenuItem("News", "/news/"), MenuItem("About", "/about/")]
        return self.sync_site(cfg)

    def sync_site(self, cfg: Optional[SiteConfig] = None) -> SiteConfig:
        """Puts who the business is, and whether it has a brand and a catalog, into site.toml for Pressroom."""
        if cfg is None:
            cfg = self.config()
            if not cfg.path.is_file():
                return cfg
        p = self.profile
        owner = Owner(name=p.name, legal_name=p.legal_name, email=p.email, phone=p.phone, address=p.address, hours=p.hours, social=dict(p.social))
        shown = [x for x in ("brand", "catalog") if self.enabled(x)]
        plugins = [*shown, *(x for x in cfg.plugins if x not in ("brand", "catalog"))]
        if cfg.owner != owner.to_dict() or cfg.plugins != plugins or not cfg.path.is_file():
            cfg.owner, cfg.plugins = owner.to_dict(), plugins
            cfg.path.parent.mkdir(parents=True, exist_ok=True)
            cfg.save()
        return cfg

    def catalog_extras(self) -> list:
        from .gui.recipe import RecipeSection
        return [RecipeSection()] if self.enabled("documents") else []

    # -- persistence --------------------------------------------------------

    @classmethod
    def is_workspace(cls, folder: Path) -> bool:
        return (Path(folder) / WORKSPACE_FILE).is_file()

    @classmethod
    def open(cls, folder: Path) -> "Workspace":
        root = Path(folder).expanduser().resolve()
        path = root / WORKSPACE_FILE
        if not path.is_file():
            raise WorkspaceError(f"{root} has no {WORKSPACE_FILE}")
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise WorkspaceError(f"{path}: {exc}") from exc
        profile = Profile.from_dict(data)
        if not profile.name:
            raise WorkspaceError(f"{path}: [business] name is required")
        return cls(root=root, profile=profile)

    @classmethod
    def find(cls, start: Path) -> Optional["Workspace"]:
        """The workspace containing ``start``, searching upwards."""
        here = Path(start).expanduser().resolve()
        for folder in (here, *here.parents):
            if cls.is_workspace(folder):
                return cls.open(folder)
        return None

    @classmethod
    def create(cls, folder: Path, name: str, kind: str = "business",
               plugins: Optional[list[str]] = None) -> "Workspace":
        root = Path(folder).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        if (root / WORKSPACE_FILE).exists():
            raise WorkspaceError(f"{root} is already a workspace")
        if plugins is None:
            plugins = ["brand", "site"] if kind == "personal" else ["brand", "site", "catalog", "documents"]
        wants = list(plugins)
        enabled = list(dict.fromkeys("catalog" if p == "software" else p for p in wants))
        ws = cls(root=root, profile=Profile(name=name, kind=kind, plugins=enabled))
        ws.save()
        if "software" in wants:
            from indevlin.conduits.proprietor.catalog import Categories
            cats = Categories.load(ws)
            cats.ensure("Software", "software")
            if "catalog" in wants:
                cats.ensure("Catalog", "made-to-order")
            cats.save()
        for p in ws.plugins():
            p.initialise(ws)
        return ws

    def save(self) -> Path:
        header = ("# Workspace settings. Edited by the application; safe to edit by hand.\n"
                  "# Everything else lives at fixed places beside this file.\n\n")
        self.config_path.write_text(header + dumps(self.profile.to_dict()), encoding="utf-8")
        self.sync_site()
        return self.config_path
