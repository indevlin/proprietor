from pathlib import Path

from indevlin.conduits.common.frontmatter import DocFile
from indevlin.conduits.proprietor.catalog import Categories, items, shown_materials
from indevlin.conduits.proprietor.catalog_migrate import migrate
from indevlin.conduits.pressroom.site import SiteConfig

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
    urls = {it.id: it.url(cats) for it in items(ws)}
    assert urls["edld"] == "/software/edld/" and urls["face"] == "/software/wear-os/face/" and urls["table"] == "/catalog/furniture/table/" or urls["table"] == "/catalog/table/"
    assert shown_materials(by_id["table"].data) == ["Pine"]
    assert DocFile.read(by_id["edld"].path).data["format"] == 1
    assert any("site.toml" in line for line in report)


def test_override_kind_and_orders(tmp_path):
    ws = legacy(tmp_path)
    migrate(ws)
    ws = Workspace.open(ws.root)
    p = ws.records("catalog") / "catalog" / "kit.md"
    p.write_text("---\nformat: 1\nkind: item\ncategory: Catalog\ntype: software\ntitle: Kit\n"
                 "software: {tagline: Code}\n---\n", encoding="utf-8")
    from proprietor.recipes import products
    assert sorted(x.id for x in products(ws)) == ["idea", "table"]
    kit = next(i for i in items(ws) if i.title == "Kit")
    assert kit.kind(Categories.load(ws)) == "software"
