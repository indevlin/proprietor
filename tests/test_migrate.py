from indevlin.conduits.pressroom.site import SiteConfig

from proprietor.migrate.hugo import hugo_to_jinja, migrate
from proprietor.workspace import Workspace


def test_partial_translation():
    out, left = hugo_to_jinja('{{/* note */}}<a href="{{ "/x/" | relURL }}">x</a>'
                              '{{ with site.Params.social.github }}<a href="{{ . }}">GH</a>{{ end }}')
    assert out == "{# note #}<a href=\"{{ '/x/'|rel_url }}\">x</a>{% if site.social.github %}<a href=\"{{ site.social.github }}\">GH</a>{% endif %}"
    assert left == []


def test_migrate_minimal_site(tmp_path):
    src = tmp_path / "hugo"
    (src / "content" / "software").mkdir(parents=True)
    (src / "static" / "res").mkdir(parents=True)
    (src / "hugo.yaml").write_text("baseURL: https://x.example/\ntitle: X\nparams:\n  business: {email: a@b.c}\n"
                                   "menu:\n  main:\n    - {name: Home, url: /, weight: 1}\n", encoding="utf-8")
    (src / "static" / "res" / "brand.css").write_text(":root{--color1:#eee;--color4:#036}", encoding="utf-8")
    (src / "content" / "_index.md").write_text("---\ntitle: X\n---\nHi\n", encoding="utf-8")
    (src / "content" / "software" / "_index.md").write_text("---\ntitle: Software\n---\n", encoding="utf-8")
    (src / "content" / "software" / "a.md").write_text(
        "---\ntitle: A\nsoftware:\n  platforms: [Linux]\n---\nText\n", encoding="utf-8")
    report = migrate(src, tmp_path / "ws", name="X Co")
    ws = Workspace.open(tmp_path / "ws")
    assert ws.profile.email == "a@b.c" and "catalog" in ws.profile.plugins
    rec = (ws.records("catalog") / "software" / "a.md").read_text()
    assert rec.startswith("---\nformat: 1\nkind: item\ncategory: Software\n") and "platforms: [Linux]" in rec
    assert "--color4: #036" in (ws.brand_dir / "brand.css").read_text()
    cfg = SiteConfig.load(ws.site_dir / "site.toml")
    assert cfg.base_url == "https://x.example/" and cfg.owner["email"] == "a@b.c" and "catalog" in cfg.plugins
    assert any("site.toml" in line for line in report)
