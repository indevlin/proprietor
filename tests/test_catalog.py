from pathlib import Path

from proprietor.plugins.catalog.migrate import migrate
from proprietor.plugins.catalog.model import Categories, items
from proprietor.site.build import Builder
from proprietor.workspace import Workspace


def legacy(tmp_path: Path) -> Workspace:
    ws = Workspace.create(tmp_path / "biz", "Shop", plugins=["brand", "site", "software", "documents"])
    sw = ws.records("software")
    (sw / "wear-os").mkdir(parents=True)
    (sw / "edld.md").write_text("---\nformat: 1\nkind: software\ntitle: ED Live Dashboard\nlinkTitle: EDLD\n"
                                "categories: [Applications]\ntags: [New Releases]\nplatforms: [Linux]\n"
                                "software: {tagline: Hi, url: \"https://x\"}\n---\nText\n", encoding="utf-8")
    (sw / "wear-os" / "face.md").write_text("---\nformat: 1\nkind: software\ntitle: Face\n"
                                            "categories: [Wear OS]\n---\n", encoding="utf-8")
    pr = ws.records("products")
    pr.mkdir(parents=True, exist_ok=True)
    (pr / "table.md").write_text("---\nformat: 1\nkind: product\nid: table\ntitle: Table\n"
                                 "listing: {price: 480, blurb: A table, category: Furniture}\n"
                                 "materials: {pine: {model: unit, unit: each, cost: 12, label: Pine}}\nlines: []\n---\n",
                                 encoding="utf-8")
    (pr / "idea.md").write_text("---\nformat: 1\nkind: product\nid: idea\ntitle: Idea\n---\n", encoding="utf-8")
    from proprietor.site.config import SiteConfig
    cfg = SiteConfig.load(ws.site_dir / "site.toml")
    cfg.params["software"] = {"filters": [{"taxonomy": "categories", "term": "Applications"},
                                          {"taxonomy": "categories", "term": "Games"},
                                          {"taxonomy": "categories", "term": "Wear OS"},
                                          {"taxonomy": "tags", "term": "New Releases"}]}
    cfg.save()
    return ws


def test_migrate_keeps_urls_and_builds_tree(tmp_path):
    ws = legacy(tmp_path)
    report = migrate(ws)
    assert not ws.records("software").exists() and not ws.records("products").exists()
    ws = Workspace.open(ws.root)
    assert ws.profile.plugins == ["brand", "site", "catalog", "documents"]
    cats = Categories.load(ws)
    assert [c.path for c in cats.all()] == ["Software", "Software/Applications", "Software/Games",
                                            "Software/Wear OS", "Catalog", "Catalog/Furniture"]
    assert cats.kind_of("Software/Wear OS") == "software" and cats.kind_of("Catalog/Furniture") == "made-to-order"
    by_id = {it.id: it for it in items(ws)}
    assert by_id["idea"].draft and by_id["table"].data["description"] == "A table"
    assert "category" not in by_id["table"].data["listing"]
    out = Builder(ws).build().out
    for rel in ("software/edld", "software/wear-os/face", "catalog/table", "software/applications",
                "software/wear-os", "catalog/furniture"):
        assert (out / rel / "index.html").is_file(), rel
    assert not (out / "catalog" / "idea").exists()
    assert "url=https://example.com/software/applications/" in (out / "categories" / "applications" / "index.html").read_text()
    edld = (out / "software" / "edld" / "index.html").read_text()
    assert ">Applications</a>" in edld
    home = (out / "software" / "index.html").read_text()
    assert "All software" in home and ">Games <span class=\"chip-count\">0" in home
    assert "/software/edld/" in (out / "software" / "index.xml").read_text()
    assert "$480.00" in (out / "catalog" / "furniture" / "index.html").read_text()
    assert "12" not in (out / "catalog" / "table" / "index.html").read_text().split("<main")[1].split("Pine")[0][-40:]
    assert any("site.toml" in line for line in report)


def test_override_kind_and_orders(tmp_path):
    ws = legacy(tmp_path)
    migrate(ws)
    ws = Workspace.open(ws.root)
    p = ws.records("catalog") / "catalog" / "kit.md"
    p.write_text("---\nformat: 1\nkind: item\ncategory: Catalog\ntype: software\ntitle: Kit\n"
                 "software: {tagline: Code}\n---\n", encoding="utf-8")
    from proprietor.plugins.catalog import products
    assert sorted(x.id for x in products(ws)) == ["idea", "table"]
    out = Builder(ws).build().out
    assert "sw-head" in (out / "catalog" / "kit" / "index.html").read_text()


def test_local_build_links(tmp_path):
    ws = legacy(tmp_path)
    migrate(ws)
    ws = Workspace.open(ws.root)
    out = Builder(ws, local=True).build().out
    page = (out / "software" / "edld" / "index.html").read_text()
    assert 'href="../../res/brand.css"' in page
    assert 'href="../applications/index.html"' in page
    assert 'href="https://x"' in page
