"""Software: titles you publish, each with its own page on the website.

A title is a record in records/software/ (subfolders allowed; the URL
follows the path: records/software/wear-os/mindig.md is
/software/wear-os/mindig/). Its front matter is what the page shows:

    format: 1
    kind: software
    title: "ED Live Dashboard"
    linkTitle: "EDLD"
    date: 2026-10-19
    description: "One sentence for cards."
    categories: ["Applications"]
    tags: ["Elite Dangerous"]           status first: New Releases, In Development
    platforms: ["Linux", "Windows"]     each links to /platforms/<name>/
    software:
      tagline, icon, hero {src, caption, fit}, images [{src, caption}],
      requires, price, license, version, package, privacy,
      url, url_label, pending_label, links [{label, url}], related [names]
    sale:                               optional, for paid titles
      price: 4.99
      currency: "$"
      note: "one-time purchase"

The body is the page text.
"""

from __future__ import annotations

from pathlib import Path

from .. import HomeBlock, Panel, Plugin
from ...site.content import Page, split_front_matter

DROP = ("format", "kind", "mdocket")


def load_titles(ws) -> list[Page]:
    root = ws.records("software")
    pages: list[Page] = []
    if not root.is_dir():
        return pages
    for path in sorted(root.rglob("*.md")):
        if path.name.startswith(("_", ".")):
            continue
        data, body = split_front_matter(path.read_text(encoding="utf-8"))
        if data.get("kind") not in (None, "software"):
            continue
        rel = path.relative_to(root)
        slug = str(data.get("slug") or rel.stem)
        url = "/software/" + "/".join([*rel.parent.parts, slug]) + "/"
        params = {k: v for k, v in data.items() if k not in DROP}
        pages.append(Page(kind="page", path=url, params=params, body=body, source=path,
                          section="software", origin="software"))
    return pages


def price_text(page) -> str:
    sale = page.params.get("sale") or {}
    s = page.params.get("software") or {}
    if isinstance(sale, dict) and sale.get("price") not in (None, ""):
        try:
            amount = f"{float(sale['price']):.2f}"
        except (TypeError, ValueError):
            amount = str(sale["price"])
        text = f"{sale.get('currency', '$')}{amount}"
        if sale.get("note"):
            text += f" ({sale['note']})"
        return text
    return str(s.get("price") or "")


class SoftwarePlugin(Plugin):
    id = "software"
    name = "Software"
    summary = "Apps and games you publish: a catalogue with a page for each title."
    glyph = "app"
    requires = ("site",)

    def initialise(self, ws) -> None:
        ws.records("software").mkdir(parents=True, exist_ok=True)
        idx = ws.site_dir / "content" / "software" / "_index.md"
        if not idx.exists():
            idx.parent.mkdir(parents=True, exist_ok=True)
            idx.write_text("---\ntitle: Software\n---\n", encoding="utf-8")

    def taxonomies(self) -> dict[str, str]:
        return {"platform": "platforms"}

    def site_pages(self, ws, site) -> list:
        return load_titles(ws)

    def site_css(self, ws, site) -> list[str]:
        return ["/res/software.css"]

    def site_helpers(self, builder) -> dict:
        def sorted_titles(pages):
            from ...site.build import by_date, by_weight
            tag = (builder.config.params.get("software") or {}).get("newReleaseTag", "New Releases")
            pages = [p for p in pages if p.kind == "page"]
            new = [p for p in by_date(pages) if tag in (p.params.get("tags") or [])]
            rest = [p for p in by_weight(pages) if tag not in (p.params.get("tags") or [])]
            return {"new": new, "rest": rest}
        return {"software_sorted": sorted_titles, "software_price": price_text}

    def home_blocks(self) -> list[HomeBlock]:
        return [HomeBlock("new_releases", "New releases", "Titles tagged New Releases, as large cards."),
                HomeBlock("software", "Software", "Six more titles, as cards."),
                HomeBlock("software_filters", "Software filters", "The filter chips.")]

    def panels(self) -> list[Panel]:
        def factory(ws, window):
            from ...gui.records_panel import SoftwarePanel
            return SoftwarePanel(ws, window)
        return [Panel("software", "Software", "app", factory, order=30)]

    def checks(self, ws) -> list[str]:
        out = []
        for p in load_titles(ws):
            s = p.params.get("software") or {}
            for key in ("icon",):
                src = s.get(key)
                if src and not (ws.site_dir / "static" / src.lstrip("/")).is_file():
                    out.append(f"{p.source.name}: {key} {src} not found in site/static")
        return out


PLUGIN = SoftwarePlugin()
