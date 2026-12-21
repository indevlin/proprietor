"""Turning a Hugo site into a workspace.

    migrate(hugo_site, workspace_folder, name="Indevlin, LLC")

What moves where:

    hugo.yaml                  -> site/site.toml (+ business.toml contact details)
    brand CSS (mounted)        -> brand/brand.toml, brand/brand.css
    static/res/fonts.css       -> brand/brand.toml [[fonts.face]]
    static/fonts/              -> brand/fonts/
    content/software/*.md      -> records/catalog/software/ (category Software/<category>)
    content/catalog/*.md       -> records/catalog/catalog/ (category Catalog/<category>)
    content/** (the rest)      -> site/content/
    static/** (the rest)       -> site/static/
    layouts/partials/custom_{head,foot}.html
                               -> site/templates/partials/{head,foot}_extra.html

The site's own layouts and shortcode templates are not carried over: the
built-in theme and shortcodes take their place. The report lists them; a
build warns about any shortcode the content uses that has no counterpart.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Optional

import yaml

from indevlin.conduits.common.text import split_front_matter
from indevlin.conduits.pressroom.site import SITE_FILE, MenuItem, SiteConfig
from indevlin.conduits.proprietor.brand import from_css
from ..workspace import Profile, Workspace, WORKSPACE_FILE

CONFIG_NAMES = ("hugo.yaml", "hugo.yml", "config.yaml", "config.yml", "hugo.toml", "config.toml")
SITE_PARAMS = ("description", "tagline", "footer", "notice", "author")

#: Font Awesome names -> glyph names, for icons in page text.
FA_GLYPHS = {"github": "github", "github-square": "github", "github-alt": "github",
             "linkedin": "linkedin", "linkedin-in": "linkedin", "envelope": "mail",
             "envelope-o": "mail", "phone": "phone", "rss": "rss", "home": "home",
             "globe": "globe", "link": "link", "external-link": "external-link",
             "discord": "discord", "mastodon": "mastodon", "youtube": "youtube"}
FA_LABELS = {"github": "GitHub", "linkedin": "LinkedIn", "discord": "Discord",
             "mastodon": "Mastodon", "youtube": "YouTube", "mail": "Email"}
_FA_ICON = re.compile(r'<i class="fa[srbl]? fa-([a-z0-9-]+)((?: fa-[a-z0-9-]+)*)"\s*(?:aria-hidden="true")?\s*>\s*</i>')


def fa_to_glyphs(text: str) -> tuple[str, list[str]]:
    found = []

    def sub(m: re.Match) -> str:
        name = FA_GLYPHS.get(m.group(1), m.group(1))
        size = re.search(r"fa-([23])x", m.group(2) or "")
        found.append(m.group(1))
        lab = FA_LABELS.get(name, "")
        args = f'"{name}"' + (f' class="glyph-{size.group(1)}x"' if size else "") + (f' label="{lab}"' if lab else "")
        return "{{< glyph " + args + " >}}"
    return _FA_ICON.sub(sub, text), found


def _load_config(src: Path) -> dict:
    for name in CONFIG_NAMES:
        path = src / name
        if path.is_file():
            if name.endswith(".toml"):
                import tomllib
                return tomllib.loads(path.read_text(encoding="utf-8"))
            return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raise FileNotFoundError(f"no Hugo configuration in {src}")


def _mounts(cfg: dict) -> list[dict]:
    return list(((cfg.get("module") or {}).get("mounts")) or [])


# ---------------------------------------------------------------------------
# Hugo template snippets -> Jinja (the small subset site partials use)
# ---------------------------------------------------------------------------

def _expr(go: str) -> str:
    e = go.strip()
    e = re.sub(r"\bsite\.Params\.social\.", "site.social.", e)
    e = re.sub(r"\bsite\.Params\.business\.", "site.business.", e)
    e = re.sub(r"\bsite\.Params\.(" + "|".join(SITE_PARAMS) + r")\b", r"site.config.\1", e)
    e = re.sub(r"\b(?:site|\.Site)\.Params\.", "site.params.", e)
    e = re.sub(r"\b(?:site|\.Site)\.Title\b", "site.title", e)
    e = re.sub(r'"([^"]*)"', r"'\1'", e)
    e = re.sub(r"\s*\|\s*relURL", "|rel_url", e)
    e = re.sub(r"\s*\|\s*absURL", "|abs_url", e)
    e = re.sub(r"\s*\|\s*markdownify", "|markdownify", e)
    e = re.sub(r"\s*\|\s*safeHTML", "|safe", e)
    return e


def hugo_to_jinja(text: str) -> tuple[str, list[str]]:
    """Translate a simple Hugo partial. Returns (jinja, untranslated bits)."""
    out = re.sub(r"\{\{-?\s*/\*(.*?)\*/\s*-?\}\}", lambda m: "{#" + m.group(1) + "#}", text, flags=re.S)
    out = re.sub(r'\{\{-?\s*if fileExists "version"\s*-?\}\}(.*?)\{\{-?\s*readFile "version" \| chomp\s*-?\}\}(.*?)\{\{-?\s*end\s*-?\}\}',
                 lambda m: "{% if site.version %}" + m.group(1) + "{{ site.version }}" + m.group(2) + "{% endif %}", out, flags=re.S)

    def with_block(m: re.Match) -> str:
        var = _expr(m.group(1))
        body = re.sub(r"\{\{-?\s*\.\s*(\|[^}]*)?-?\}\}",
                      lambda b: "{{ " + var + (_expr(b.group(1)) if b.group(1) else "") + " }}", m.group(2))
        return "{% if " + var + " %}" + body + "{% endif %}"

    prev = None
    while prev != out:
        prev = out
        out = re.sub(r"\{\{-?\s*with\s+([^{}]+?)\s*-?\}\}((?:(?!\{\{-?\s*(?:with|end)\b).)*?)\{\{-?\s*end\s*-?\}\}",
                     with_block, out, flags=re.S)
    out = re.sub(r"\{\{-?\s*([^{}%#]+?)\s*-?\}\}", lambda m: "{{ " + _expr(m.group(1)) + " }}", out)
    leftovers = re.findall(r"\{\{[^}]*\b(?:range|define|partial|template|else)\b[^}]*\}\}|\{\{[^}]*\.Params[^}]*\}\}", out)
    return out, leftovers


# ---------------------------------------------------------------------------

def _rel(target: Path, start: Path) -> str:
    return os.path.relpath(target, start).replace(os.sep, "/")


def _insert_keys(text: str, keys: dict) -> str:
    """Add keys at the top of a file's front matter, keeping its formatting."""
    head = "".join(f"{k}: {v}\n" for k, v in keys.items())
    if text.startswith("---"):
        nl = text.index("\n") + 1
        return text[:nl] + head + text[nl:]
    return "---\n" + head + "---\n\n" + text


def _hoist_platforms(text: str) -> str:
    """software.platforms -> top-level platforms (the taxonomy)."""
    data, _ = split_front_matter(text)
    if "platforms" in data or not isinstance(data.get("software"), dict):
        return text
    plats = data["software"].get("platforms")
    if not plats:
        return text
    text = re.sub(r"^  platforms:.*\n", "", text, count=1, flags=re.M)
    line = "platforms: [" + ", ".join(f'"{p}"' for p in plats) + "]\n"
    return re.sub(r"^(software:)", line + r"\1", text, count=1, flags=re.M)


def migrate(src: Path, dest: Path, name: str, kind: str = "business",
            brand_css: Optional[Path] = None) -> list[str]:
    src = Path(src).expanduser().resolve()
    dest = Path(dest).expanduser().resolve()
    report: list[str] = [f"migrating {src} -> {dest}"]
    cfg = _load_config(src)
    params = dict(cfg.get("params") or {})
    content = src / "content"

    # -- workspace -------------------------------------------------------------
    plugins = ["brand", "site"]
    if (content / "software").is_dir() or (content / "catalog").is_dir():
        plugins.append("catalog")
    if kind == "business" and (content / "catalog").is_dir():
        plugins.append("documents")
    dest.mkdir(parents=True, exist_ok=True)
    if (dest / WORKSPACE_FILE).is_file():
        ws = Workspace.open(dest)
        for p in plugins:
            if p not in ws.profile.plugins:
                ws.profile.plugins.append(p)
    else:
        ws = Workspace(root=dest, profile=Profile(name=name, kind=kind, plugins=plugins))
    biz = params.pop("business", {}) or {}
    prof = ws.profile
    prof.legal_name = prof.legal_name or str(biz.get("legalName", ""))
    prof.email = prof.email or str(biz.get("email", ""))
    prof.phone = prof.phone or str(biz.get("phone", ""))
    prof.address = prof.address or str(biz.get("address", "")).strip()
    prof.hours = prof.hours or str(biz.get("hours", ""))
    prof.website = prof.website or str(cfg.get("baseURL") or cfg.get("baseurl") or "")
    social = params.pop("social", {}) or {}
    prof.social.update({k: str(v) for k, v in social.items() if v})
    ws.save()
    report.append(f"  business.toml: {', '.join(prof.plugins)}")

    # -- brand -----------------------------------------------------------------
    brand_dir = ws.brand_dir
    brand_dir.mkdir(parents=True, exist_ok=True)
    css_path = brand_css
    if css_path is None:
        for m in _mounts(cfg):
            if str(m.get("target", "")).endswith("res/brand.css"):
                css_path = (src / m["source"]).resolve()
        for cand in (src / "assets/res/brand.css", src / "static/res/brand.css"):
            if css_path is None and cand.is_file():
                css_path = cand
    fonts_css_path = next((p for p in (src / "static/res/fonts.css", src / "assets/res/fonts.css") if p.is_file()), None)
    if (brand_dir / "brand.toml").is_file():
        report.append("  brand: brand.toml already exists, left as is")
    else:
        css = css_path.read_text(encoding="utf-8") if css_path and css_path.is_file() else ""
        fonts_css = fonts_css_path.read_text(encoding="utf-8") if fonts_css_path else ""
        brand = from_css(css, name=str(cfg.get("title") or name), fonts_css=fonts_css)
        if "paper" not in brand.colors and "color3" in brand.colors:
            brand.colors["paper"] = brand.colors["color3"]
        for banner in ("banner.svg", "banner.png"):
            if (src / "static/images" / banner).is_file():
                (brand_dir / "logo").mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / "static/images" / banner, brand_dir / "logo" / banner)
                brand.logo.setdefault("lockup", banner)
        for fav in ("favicon.svg",):
            if (src / "static" / fav).is_file():
                (brand_dir / "logo").mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / "static" / fav, brand_dir / "logo" / "mark.svg")
                brand.logo.setdefault("mark", "mark.svg")
        brand.save(brand_dir / "brand.toml")
        brand.write_css()
        report.append(f"  brand: {len(brand.colors)} colours, {len(brand.faces)} font files"
                      + (f" (from {css_path.name})" if css_path else " (no brand CSS found: defaults)"))
    fonts_src = src / "static" / "fonts"
    if fonts_src.is_dir():
        (brand_dir / "fonts").mkdir(parents=True, exist_ok=True)
        for f in fonts_src.iterdir():
            if f.is_file():
                shutil.copy2(f, brand_dir / "fonts" / f.name)

    # -- site.toml ------------------------------------------------------------------
    site_dir = ws.site_dir
    site_dir.mkdir(parents=True, exist_ok=True)
    menu = sorted(((cfg.get("menu") or {}).get("main") or []), key=lambda m: m.get("weight", 0))
    taxonomies = {k: v for k, v in (cfg.get("taxonomies") or {"category": "categories", "tag": "tags"}).items()
                  if not str(k).startswith("_") and k != "platform"}
    mounts = {}
    for m in _mounts(cfg):
        target = str(m.get("target", ""))
        if target.startswith("assets/policies/"):
            mounts[target[len("assets/"):]] = _rel((src / m["source"]).resolve(), site_dir)
    sc = SiteConfig(
        title=str(cfg.get("title", name)),
        base_url=str(cfg.get("baseURL") or cfg.get("baseurl") or "/"),
        language=str(cfg.get("locale") or cfg.get("languageCode") or "en-us"),
        robots=bool(cfg.get("enableRobotsTXT", True)),
        analytics_id=str(((cfg.get("services") or {}).get("googleAnalytics") or {}).get("id") or ""),
        menu=[MenuItem(str(m.get("name", "")), str(m.get("url", "/"))) for m in menu],
        taxonomies=taxonomies, mounts=mounts,
    )
    for key in SITE_PARAMS:
        if params.get(key):
            setattr(sc, key, str(params.pop(key)))
        else:
            params.pop(key, None)
    sc.params = {k: v for k, v in params.items() if v not in (None, "", [], {})}
    if kind == "personal":
        sc.home = ["news_summaries", "recent"]
    sc.save(site_dir / SITE_FILE)
    report.append(f"  site.toml: {sc.title} at {sc.base_url}")

    # -- content -----------------------------------------------------------------------
    moved = {"software": 0, "products": 0, "pages": 0}
    if content.is_dir():
        for path in sorted(content.rglob("*")):
            if path.is_dir():
                continue
            rel = path.relative_to(content)
            top = rel.parts[0] if len(rel.parts) > 1 else ""
            if path.suffix == ".md" and top == "software" and path.name != "_index.md":
                target = ws.records("software") / Path(*rel.parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                text = _hoist_platforms(path.read_text(encoding="utf-8"))
                target.write_text(_insert_keys(text, {"format": 1, "kind": "software"}), encoding="utf-8")
                moved["software"] += 1
            elif path.suffix == ".md" and top == "catalog" and path.name != "_index.md":
                target = ws.records("products") / rel.name
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    text = path.read_text(encoding="utf-8")
                    target.write_text(_insert_keys(text, {"format": 1, "kind": "product", "id": path.stem}), encoding="utf-8")
                    moved["products"] += 1
            else:
                target = site_dir / "content" / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                if path.suffix == ".md":
                    text, icons = fa_to_glyphs(path.read_text(encoding="utf-8"))
                    target.write_text(text, encoding="utf-8")
                    if icons:
                        report.append(f"  {rel}: Font Awesome icons -> glyphs ({', '.join(icons)})")
                else:
                    shutil.copy2(path, target)
                moved["pages"] += 1
    report.append(f"  content: {moved['pages']} files to site/content, {moved['software']} software records, "
                  f"{moved['products']} product records")
    if moved["software"] or moved["products"]:
        ws.save()
        from indevlin.conduits.proprietor.catalog_migrate import migrate as catalog_migrate
        report += catalog_migrate(ws)

    # -- static ---------------------------------------------------------------------------
    static = src / "static"
    skip = {Path("res/fonts.css"), Path("res/brand.css")}
    themeless = not cfg.get("theme")
    if themeless:
        skip.add(Path("res/default.css"))
        if css_path is not None and static in css_path.parents:
            skip.add(css_path.relative_to(static))
    n = 0
    dropped = set()
    if static.is_dir():
        for path in static.rglob("*"):
            rel = path.relative_to(static)
            if path.is_dir() or rel in skip or rel.parts[0] == "fonts":
                continue
            if rel.parts[:2] in (("res", "fa"), ("res", "webfonts")):
                dropped.add("Font Awesome")
                continue
            target = site_dir / "static" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            n += 1
    report.append(f"  static: {n} files" + (f" (left out: {', '.join(sorted(dropped))}; icons come from glyphs)" if dropped else ""))
    if themeless and (static / "res/default.css").is_file():
        report.append("  static/res/default.css left out: the built-in theme replaces the site's own layouts")

    # -- version file -----------------------------------------------------------------------
    if (src / "version").is_file() and not (site_dir / "version").exists():
        shutil.copy2(src / "version", site_dir / "version")

    # -- layouts -------------------------------------------------------------------------------
    layouts = src / "layouts"
    if layouts.is_dir():
        for hugo_name, ours in (("custom_head.html", "head_extra.html"), ("custom_foot.html", "foot_extra.html")):
            p = layouts / "partials" / hugo_name
            source_text = p.read_text(encoding="utf-8") if p.is_file() else ""
            source_text = "\n".join(l for l in source_text.splitlines()
                                    if "fa.min.css" not in l and "font-awesome" not in l.lower())
            if ours == "head_extra.html" and not cfg.get("theme"):
                base = layouts / "_default" / "baseof.html"
                base_text = base.read_text(encoding="utf-8") if base.is_file() else ""
                brand_name = css_path.name if css_path else ""
                for css in re.findall(r'href="\{\{\s*"(/res/[^"]+\.css)"\s*\|\s*relURL\s*\}\}"', base_text):
                    if not css.endswith(("/default.css", "/" + brand_name)):
                        source_text += f'\n<link rel="stylesheet" href="{{{{ "{css}" | relURL }}}}">'
                for js in re.findall(r'src="\{\{\s*"(/res/[^"]+\.js)"\s*\|\s*relURL\s*\}\}"', base_text):
                    source_text += f'\n<script src="{{{{ "{js}" | relURL }}}}" defer></script>'
            if source_text.strip() and re.sub(r"\{\{-?\s*/\*.*?\*/\s*-?\}\}", "", source_text, flags=re.S).strip():
                jinja, left = hugo_to_jinja(source_text)
                jinja = re.sub(r"\{#(?:(?!#\}).)*Font Awesome.*?#\}\n?", "", jinja, flags=re.S)
                target = site_dir / "templates" / "partials" / ours
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(jinja, encoding="utf-8")
                report.append(f"  templates/partials/{ours} from {hugo_name}"
                              + (f" — check by hand: {left}" if left else ""))
        others = [str(p.relative_to(layouts)) for p in layouts.rglob("*.html")
                  if p.name not in ("custom_head.html", "custom_foot.html")]
        if others:
            report.append(f"  layouts not carried over (the built-in theme replaces them): {', '.join(sorted(others))}")
    return report
