"""What a business gives Pressroom: site.toml, the first pages, the brand. Pressroom builds them."""

from pathlib import Path

from indevlin.conduits.common.frontmatter import DocFile
from indevlin.conduits.pressroom.site import SiteConfig
from indevlin.conduits.proprietor.brand import contrast, from_css

from proprietor.workspace import Workspace


def make(tmp_path: Path, plugins=None) -> Workspace:
    return Workspace.create(tmp_path / "biz", "Test Shop", plugins=plugins or ["brand", "site", "catalog"])


def test_a_new_business_has_a_site_for_pressroom(tmp_path):
    ws = make(tmp_path)
    cfg = SiteConfig.load(ws.site_dir / "site.toml")
    assert cfg.format == 1 and cfg.title == "Test Shop" and [m.url for m in cfg.menu] == ["/", "/news/", "/about/"]
    assert cfg.plugins == ["brand", "catalog"] and cfg.owner == {"name": "Test Shop"}
    assert DocFile.read(ws.site_dir / "content" / "_index.md").data["title"] == "Test Shop"
    assert (ws.brand_dir / "brand.toml").is_file() and (ws.brand_dir / "brand.css").is_file()


def test_site_toml_follows_the_business(tmp_path):
    ws = make(tmp_path)
    cfg = SiteConfig.load(ws.site_dir / "site.toml")
    cfg.theme, cfg.plugins = "webcomic", [*cfg.plugins, "extra"]
    cfg.save()
    ws.profile.email, ws.profile.social = "hi@shop.example", {"github": "https://github.com/shop"}
    ws.profile.plugins = [p for p in ws.profile.plugins if p != "catalog"]
    ws.save()
    cfg = SiteConfig.load(ws.site_dir / "site.toml")
    assert cfg.theme == "webcomic" and cfg.plugins == ["brand", "extra"]
    assert cfg.owner == {"name": "Test Shop", "email": "hi@shop.example", "social": {"github": "https://github.com/shop"}}


def test_no_site_no_site_toml(tmp_path):
    ws = make(tmp_path, ["brand", "documents"])
    ws.save()
    assert not (ws.site_dir / "site.toml").exists()


def test_brand_from_css():
    b = from_css(":root{--color1:#fff;--color2:#000;--font-primary:\"X\",sans-serif;--logo-weight:700}\n"
                 "/* @media (prefers-color-scheme: dark) { :root { --color1:#000; } } */")
    assert b.colors == {"color1": "#fff", "color2": "#000"}
    assert b.fonts["primary"] == '"X",sans-serif'
    assert b.vars == {"logo-weight": "700"}
    assert b.dark == {"color1": "#000"} and not b.dark_enabled
    assert round(contrast("#000000", "#ffffff")) == 21
