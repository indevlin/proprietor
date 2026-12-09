from pathlib import Path

from proprietor.plugins.brand.model import contrast, from_css
from proprietor.site.build import Builder
from proprietor.site.shortcodes import parse_args
from proprietor.workspace import Workspace


def make(tmp_path: Path, plugins=None) -> Workspace:
    return Workspace.create(tmp_path / "biz", "Test Shop", plugins=plugins or ["brand", "site", "catalog"])


def test_new_workspace_builds(tmp_path):
    ws = make(tmp_path)
    (ws.site_dir / "content" / "news" / "hello.md").write_text(
        "---\ntitle: Hello\ndate: 2026-01-02\ntags: [Shop]\n---\n\nIt's \"open\".\n", encoding="utf-8")
    r = Builder(ws).build()
    out = r.out
    assert (out / "index.html").is_file()
    assert (out / "news" / "hello" / "index.html").is_file()
    assert (out / "tags" / "shop" / "index.html").is_file()
    assert (out / "sitemap.xml").is_file() and (out / "index.xml").is_file()
    assert (out / "res" / "brand.css").is_file()
    assert "It’s “open”." in (out / "news" / "hello" / "index.html").read_text()


def test_drafts_only_in_preview(tmp_path):
    ws = make(tmp_path)
    (ws.site_dir / "content" / "news" / "wip.md").write_text("---\ntitle: WIP\ndraft: true\n---\nx\n", encoding="utf-8")
    assert not (Builder(ws).build().out / "news" / "wip").exists()
    assert (Builder(ws, preview=True).build().out / "news" / "wip" / "index.html").is_file()


def test_product_costs_never_published(tmp_path):
    ws = make(tmp_path)
    (ws.records("catalog") / "table.md").write_text("""---
format: 1
kind: item
category: Catalog
id: table
title: Table
listing: {price: 480, blurb: A table}
materials:
  pine: {model: unit, unit: each, cost: 123.45, markup: 2, label: Pine}
lines: []
---
Body text.
""", encoding="utf-8")
    html = (Builder(ws).build().out / "catalog" / "table" / "index.html").read_text()
    assert "$480.00" in html and "Pine" in html
    assert "123.45" not in html


def test_software_pages_and_platforms(tmp_path):
    ws = make(tmp_path)
    from proprietor.plugins.catalog.model import Categories
    cats = Categories.load(ws)
    cats.ensure("Software", "software")
    cats.save()
    (ws.records("catalog") / "software").mkdir(parents=True)
    (ws.records("catalog") / "software" / "app.md").write_text("""---
format: 1
kind: item
category: Software
title: An App
linkTitle: APP
platforms: [Linux, macOS]
software: {tagline: Hi, url: "https://example.com"}
---
Text.
""", encoding="utf-8")
    out = Builder(ws).build().out
    page = (out / "software" / "app" / "index.html").read_text()
    assert "/platforms/macos/" in page and ">macOS<" in page
    assert (out / "platforms" / "linux" / "index.html").is_file()


def test_shortcodes(tmp_path):
    assert parse_args('src="/a b.png" caption="It \\"x\\"" wide=true "pos"') == (
        ["pos"], {"src": "/a b.png", "caption": 'It "x"', "wide": "true"})
    ws = make(tmp_path)
    (ws.site_dir / "content" / "about.md").write_text(
        '---\ntitle: About\n---\n\n{{< shots >}}\n{{< shot src="/x.png" caption="Cap" >}}\n{{< /shots >}}\n\n{{</* shot */>}}\n',
        encoding="utf-8")
    html = (Builder(ws).build().out / "about" / "index.html").read_text()
    assert '<div class="shots">' in html and "<figcaption>Cap</figcaption>" in html
    assert "{{&lt; shot &gt;}}" in html


def test_brand_from_css():
    b = from_css(":root{--color1:#fff;--color2:#000;--font-primary:\"X\",sans-serif;--logo-weight:700}\n"
                 "/* @media (prefers-color-scheme: dark) { :root { --color1:#000; } } */")
    assert b.colors == {"color1": "#fff", "color2": "#000"}
    assert b.fonts["primary"] == '"X",sans-serif'
    assert b.vars == {"logo-weight": "700"}
    assert b.dark == {"color1": "#000"} and not b.dark_enabled
    assert round(contrast("#000000", "#ffffff")) == 21
