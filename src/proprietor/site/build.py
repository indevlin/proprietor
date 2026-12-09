"""Building a site: content + plugin pages -> theme templates -> files.

    Builder(ws).build()                     dist/site, ready to publish
    Builder(ws, preview=True).build()       build/preview, drafts included

Output for a page at "/news/hello/" is news/hello/index.html; a page with
an explicit file URL ("/404.html") is written there. Every list page also
gets an RSS feed (index.xml); the site gets sitemap.xml and robots.txt.
"""

from __future__ import annotations

import datetime as dt
import html as _html
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from email.utils import format_datetime
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, TemplateNotFound, pass_context
from markupsafe import Markup

from .. import __version__
from ..identity import NAME
from ..paths import bundled
from . import markdown as md
from .config import SITE_FILE, SiteConfig
from .content import Page, humanize, load_content, urlize
from .shortcodes import Call, Processor


class BuildError(RuntimeError):
    pass


def theme_dir(name: str, site_dir: Path) -> Path:
    for candidate in (site_dir / "themes" / name, bundled("themes", name)):
        if (candidate / "templates").is_dir():
            return candidate
    raise BuildError(f"theme {name!r} not found (looked in site/themes/ and the built-in themes)")


def available_themes(site_dir: Optional[Path] = None) -> list[str]:
    names = set()
    roots = [bundled("themes")] + ([site_dir / "themes"] if site_dir else [])
    for root in roots:
        if root.is_dir():
            names.update(p.name for p in root.iterdir() if (p / "templates").is_dir())
    return sorted(names)


@dataclass
class Result:
    out: Path
    pages: int = 0
    files: int = 0
    seconds: float = 0.0
    warnings: list[str] = field(default_factory=list)


class SiteView:
    """What templates see as ``site``."""

    def __init__(self, builder: "Builder"):
        self._b = builder
        cfg = builder.config
        self.config = cfg
        self.title = cfg.title
        self.base_url = cfg.base_url
        self.params = _Attr(cfg.params)
        self.menu = cfg.menu
        self.language = cfg.language
        self.business = builder.ws.profile
        self.social = builder.ws.profile.social
        self.year = dt.date.today().year
        self.now = dt.datetime.now()
        self.generator = f"{NAME} {__version__}"
        self.css: list[str] = []
        self.preview = builder.preview
        self.version = ""
        for vf in (builder.site_dir / "version", builder.ws.root / "version"):
            if vf.is_file():
                self.version = vf.read_text(encoding="utf-8").strip()
                break

    @property
    def home(self) -> Page:
        return self._b.home

    @property
    def default_home(self) -> list[str]:
        from ..plugins.catalog import default_home
        return default_home(self._b.ws)

    @property
    def pages(self) -> list[Page]:
        return self._b.listed_pages()

    @property
    def sections(self) -> dict[str, Page]:
        return {p.path.strip("/"): p for p in self._b.pages if p.kind == "section"}

    @property
    def taxonomies(self) -> dict[str, Page]:
        return self._b.taxonomy_pages

    def get_page(self, path: str) -> Optional[Page]:
        return self._b.by_path.get("/" + str(path).strip("/") + "/" if str(path).strip("/") else "/")

    def has(self, section: str) -> bool:
        return self.get_page(section) is not None

    def regular_pages(self, section: Optional[str] = None) -> list[Page]:
        pages = [p for p in self._b.listed_pages() if section is None or p.section == section]
        return by_date(pages)

    def file_exists(self, rel: str) -> bool:
        return self._b.output_exists(rel)


class _Attr(dict):
    """A dict whose keys read as attributes, recursively, missing as empty."""

    def __getattr__(self, name):
        value = self.get(name)
        return _Attr(value) if isinstance(value, dict) else value


def leading_paragraphs(html: str, words: int) -> str:
    """The opening paragraphs of rendered HTML, until they hold ``words`` words."""
    out, count = [], 0
    for chunk in html.split("</p>"):
        if "<p>" not in chunk:
            break
        para = chunk[chunk.index("<p>"):] + "</p>"
        out.append(para)
        count += len(md.plain(para).split())
        if count >= words:
            break
    text = "".join(out)
    if text.startswith("<p>") and text.count("<p>") == 1:
        text = text[3:-4]
    return text


def by_date(pages: list[Page]) -> list[Page]:
    floor = dt.datetime.min
    return sorted(pages, key=lambda p: ((p.date.replace(tzinfo=None) if p.date else floor), p.title), reverse=True)


def by_weight(pages: list[Page]) -> list[Page]:
    """Hugo's default order: weight (0 last), then date newest first, then title."""
    floor = dt.datetime.min
    dated = sorted(pages, key=lambda p: p.link_title.lower())
    dated = sorted(dated, key=lambda p: (p.date.replace(tzinfo=None) if p.date else floor), reverse=True)
    return sorted(dated, key=lambda p: (p.weight == 0, p.weight))


class Builder:
    def __init__(self, ws, preview: bool = False, out: Optional[Path] = None,
                 base_url: Optional[str] = None, local: bool = False):
        self.ws = ws
        self.preview = preview
        self.local = local
        self.site_dir = ws.site_dir
        cfg_path = self.site_dir / SITE_FILE
        if not cfg_path.is_file():
            raise BuildError(f"{cfg_path} not found")
        self.config = SiteConfig.load(cfg_path)
        if base_url:
            self.config.base_url = base_url if base_url.endswith("/") else base_url + "/"
        if local:
            self.config.base_url = "/"
        default = ws.build_dir / "preview" if preview else ws.dist_dir / ("site-local" if local else "site")
        self.out = Path(out) if out else default
        self.theme = theme_dir(self.config.theme, self.site_dir)
        self.plugins = [p for p in ws.plugins()]
        self.warnings: list[str] = []
        self.pages: list[Page] = []
        self.by_path: dict[str, Page] = {}
        self.taxonomy_pages: dict[str, Page] = {}
        self.home: Optional[Page] = None
        self._outputs: set[str] = set()
        self.md = md.make(unsafe_html=self.config.markdown.get("unsafe_html", True),
                          typographer=self.config.markdown.get("typographer", True))
        self.shortcode_funcs: dict = {}
        for p in self.plugins:
            self.shortcode_funcs.update(p.shortcodes())
        self.processor = Processor(self._render_shortcode, lambda text: md.render(text, self.md))

    # -- messages -----------------------------------------------------------

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    # -- collecting -----------------------------------------------------------

    def taxonomies(self) -> dict[str, str]:
        tax = dict(self.config.taxonomies)
        for p in self.plugins:
            try:
                tax.update(p.taxonomies(self.ws))
            except TypeError:
                tax.update(p.taxonomies())
        return tax

    def listed_pages(self) -> list[Page]:
        return [p for p in self.pages if p.kind == "page" and p.listed and p.rendered]

    def collect(self) -> None:
        pages, self.copy_files = load_content(self.site_dir / "content")
        self.view = SiteView(self)
        for plugin in self.plugins:
            for key, func in plugin.site_helpers(self).items():
                setattr(self.view, key, func)
        for plugin in self.plugins:
            for page in plugin.site_pages(self.ws, self):
                page.origin = page.origin if page.origin != "content" else plugin.id
                pages.append(page)
        if not self.preview:
            pages = [p for p in pages if not p.draft or p.kind != "page"]

        # Home and sections
        home = next((p for p in pages if p.kind == "home"), None)
        if home is None:
            home = Page(kind="home", path="/", params={"title": self.config.title})
            pages.insert(0, home)
        self.home = home
        sections = {p.path: p for p in pages if p.kind == "section"}
        for p in pages:
            if p.kind == "page" and p.section:
                top = f"/{p.section}/"
                if top not in sections:
                    sections[top] = Page(kind="section", path=top, section=p.section)
                    pages.append(sections[top])
        for path, s in sections.items():
            s.section = path.strip("/").split("/")[0]

        # A regular page at a section's URL (content/projects.md beside
        # content/projects/) takes the place of an untitled section list.
        regular_paths = {p.path: p for p in pages if p.kind == "page" and not p.output}
        for path, s in list(sections.items()):
            if path in regular_paths and s.source is None:
                s.params["build"] = {"render": "never"}

        # Parents
        section_list = sorted(sections.values(), key=lambda s: -len(s.path))

        def owner(p: Page) -> Page:
            base = p.path
            if p.source is not None and p.kind == "page":
                rel = p.source.relative_to(self.site_dir / "content") if p.origin == "content" else None
                if rel is not None:
                    base = "/" + "/".join(rel.parent.parts) + "/"
            elif p.kind == "page":
                base = p.path.rstrip("/").rsplit("/", 1)[0] + "/"
            for s in section_list:
                if s is p:
                    continue
                if base.startswith(s.path) and (p.kind == "page" or len(s.path) < len(p.path)):
                    return s
            return home

        for p in pages:
            if p.kind in ("page", "section"):
                p.parent = owner(p)
        for p in pages:
            if p.parent is not None and p.listed:
                p.parent.pages.append(p)
        for p in pages:
            if p.kind in ("home", "section"):
                p.pages = by_weight(p.pages)

        # Taxonomies
        tax = self.taxonomies()
        listed = [p for p in pages if p.kind == "page" and p.listed]
        term_pages: dict[tuple[str, str], Page] = {}
        tax_pages: dict[str, Page] = {}
        for plural in tax.values():
            tp = Page(kind="taxonomy", path=f"/{plural}/", taxonomy=plural, parent=home)
            tax_pages[plural] = tp
            for page in listed:
                values = page.params.get(plural)
                if isinstance(values, str):
                    values = [values]
                if not isinstance(values, list):
                    continue
                for value in values:
                    if value in (None, ""):
                        continue
                    key = urlize(value)
                    tpg = term_pages.get((plural, key))
                    if tpg is None:
                        tpg = Page(kind="term", path=f"/{plural}/{key}/", term=str(value),
                                   taxonomy=plural, parent=tp)
                        term_pages[(plural, key)] = tpg
                        tp.pages.append(tpg)
                    if page not in tpg.pages:
                        tpg.pages.append(page)
                    page.terms.setdefault(plural, [])
                    if tpg not in page.terms[plural]:
                        page.terms[plural].append(tpg)
            tp.pages.sort(key=lambda t: t.term.lower())
        for t in term_pages.values():
            t.pages = by_date(t.pages)
        # A taxonomy's own _index.md (content/tags/_index.md) titles it.
        for plural, tp in tax_pages.items():
            existing = sections.get(tp.path)
            if existing is not None:
                tp.params = existing.params
                tp.body = existing.body
                pages.remove(existing)
        self.taxonomy_pages = tax_pages
        pages.extend(tax_pages.values())
        pages.extend(term_pages.values())

        self.pages = pages
        self.by_path = {}
        for p in pages:
            if p.kind == "page" and p.path in self.by_path and self.by_path[p.path].kind == "page":
                self.warn(f"two pages share {p.path}: {self.by_path[p.path].source} and {p.source}")
            if p.kind == "page" or p.path not in self.by_path or not self.by_path[p.path].rendered:
                self.by_path[p.path] = p
        for plugin in self.plugins:
            hook = getattr(plugin, "site_ready", None)
            if hook:
                hook(self)

    # -- rendering Markdown -------------------------------------------------------

    def _render_shortcode(self, call: Call) -> str:
        func = self.shortcode_funcs.get(call.name)
        if func is not None:
            try:
                return str(func(call, self))
            except Exception as exc:
                self.warn(f"{getattr(call.page, 'path', '?')}: shortcode {call.name}: {exc}")
                return ""
        try:
            template = self.env.get_template(f"shortcodes/{call.name}.html")
        except TemplateNotFound:
            self.warn(f"{getattr(call.page, 'path', '?')}: unknown shortcode {call.name!r}")
            return ""
        return template.render(args=call.args, kw=call.kw, inner=Markup(call.inner or ""),
                               page=call.page, site=self.view, call=call)

    def render_markdown(self) -> None:
        for p in self.pages:
            if not p.body:
                continue
            body = p.body
            try:
                p.content = self.processor.render_page(body, page=p, site=self.view)
            except Exception as exc:
                raise BuildError(f"{p.source or p.path}: {exc}") from exc
            if "<!--more-->" in body:
                p.summary_html = self.processor.render_page(body.split("<!--more-->")[0], page=p, site=self.view)
            else:
                p.summary_html = leading_paragraphs(p.content, 70)

    # -- templates ------------------------------------------------------------------

    def make_env(self) -> Environment:
        # Site overrides theme, theme overrides plugins' defaults.
        dirs = [self.site_dir / "templates", self.theme / "templates"]
        for plugin in self.plugins:
            d = plugin.template_dir()
            if d:
                dirs.append(d)
        env = Environment(loader=ChoiceLoader([FileSystemLoader(str(d)) for d in dirs if d.is_dir()]),
                          autoescape=True, trim_blocks=True, lstrip_blocks=True)
        base_path = "/" + self.config.base_url.split("://", 1)[-1].split("/", 1)[-1] if "://" in self.config.base_url else self.config.base_url
        base_path = base_path.rstrip("/")

        def rel_url(value) -> str:
            v = str(value or "")
            if "://" in v or v.startswith(("mailto:", "tel:", "#", "//")):
                return v
            return base_path + "/" + v.lstrip("/") if v.startswith("/") or base_path else ("/" + v.lstrip("/"))

        def abs_url(value) -> str:
            v = str(value or "")
            if "://" in v:
                return v
            return self.config.base_url.rstrip("/") + "/" + v.lstrip("/")

        def markdownify(value) -> Markup:
            return Markup(md.render_inline(str(value or "")))

        def date_long(value) -> str:
            return f"{value:%B} {value.day}, {value.year}" if value else ""

        def iso_date(value) -> str:
            return value.strftime("%Y-%m-%d") if value else ""

        def truncate(value, length: int = 160) -> str:
            v = str(value or "")
            return v if len(v) <= length else v[: length - 1].rstrip() + "…"

        @pass_context
        def term_title(ctx, page) -> str:
            return page.term or page.title

        from .images import Images
        self.images = Images(self)
        env.filters.update(rel_url=rel_url, abs_url=abs_url, markdownify=markdownify,
                           plainify=lambda v: md.plain(str(v or "")), date_long=date_long,
                           iso_date=iso_date, truncate_text=truncate, urlize=urlize,
                           humanize=humanize, term_title=term_title,
                           by_date=by_date, by_weight=by_weight, srcset=self.images.srcset,
                           urlquery=lambda v: quote(str(v or "")))
        from ..glyphs import glyph
        env.globals.update(glyph=glyph, site=None)
        return env

    def template_for(self, p: Page) -> str:
        names: list[str] = []
        if p.kind == "home":
            names = ["home.html", "list.html"]
        elif p.kind == "section":
            names = ([f"{p.layout}.html"] if p.layout else []) + [f"{p.section}/list.html", "list.html"]
        elif p.kind == "taxonomy":
            names = [f"{p.taxonomy}/terms.html", "terms.html"]
        elif p.kind == "term":
            names = [f"{p.taxonomy}/taxonomy.html", "taxonomy.html"]
        else:
            if p.layout:
                names += [f"{p.section}/{p.layout}.html", f"{p.layout}.html"]
            names += [f"{p.section}/single.html", "single.html"]
        for name in names:
            try:
                self.env.get_template(name)
                return name
            except TemplateNotFound:
                continue
        raise BuildError(f"no template for {p.kind} {p.path} (tried {', '.join(names)})")

    # -- output ------------------------------------------------------------------------

    def output_exists(self, rel: str) -> bool:
        return rel.lstrip("/") in self._outputs

    def _write(self, rel: str, data, binary: bool = False) -> None:
        target = self.out / rel.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        if binary:
            target.write_bytes(data)
        else:
            target.write_text(data, encoding="utf-8")
        self._outputs.add(rel.lstrip("/"))

    def _copy_tree(self, src: Path, dest_rel: str = "") -> int:
        n = 0
        if not src or not src.is_dir():
            return 0
        for path in src.rglob("*"):
            if path.is_file() and not any(part.startswith(".") for part in path.relative_to(src).parts):
                rel = (Path(dest_rel) / path.relative_to(src)).as_posix()
                target = self.out / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                self._outputs.add(rel)
                n += 1
        return n

    def page_file(self, p: Page) -> str:
        if p.output:
            return p.output.lstrip("/")
        return (p.path.strip("/") + "/index.html").lstrip("/")

    def render_page(self, p: Page) -> str:
        template = self.env.get_template(self.template_for(p))
        return template.render(page=p, site=self.view)

    def feed(self, p: Page) -> str:
        if p.kind == "home":
            source = self.listed_pages()
        elif p.kind == "section":
            source = self._recursive(p)
        elif p.kind == "taxonomy":
            source = p.pages
        else:
            source = p.regular_pages
        items = by_date([x for x in source if x.kind == "page" or p.kind == "taxonomy"])
        base = self.config.base_url.rstrip("/")
        title = self.config.title if p.kind == "home" else f"{p.term or p.title} on {self.config.title}"
        out = ['<?xml version="1.0" encoding="utf-8" standalone="yes"?>',
               '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">', "  <channel>",
               f"    <title>{_html.escape(title)}</title>", f"    <link>{base}{p.path}</link>",
               f"    <description>Recent content on {_html.escape(self.config.title)}</description>",
               f"    <generator>{_html.escape(self.view.generator)}</generator>",
               f"    <language>{self.config.language}</language>",
               f'    <atom:link href="{base}{p.path}index.xml" rel="self" type="application/rss+xml" />']
        for x in items:
            out += ["    <item>", f"      <title>{_html.escape(x.term or x.title)}</title>",
                    f"      <link>{base}{x.url}</link>"]
            if x.date:
                d = x.date if x.date.tzinfo else x.date.replace(tzinfo=dt.timezone.utc)
                out.append(f"      <pubDate>{format_datetime(d)}</pubDate>")
            out += [f"      <guid>{base}{x.url}</guid>",
                    f"      <description>{_html.escape(x.summary_html or x.description)}</description>",
                    "    </item>"]
        out += ["  </channel>", "</rss>"]
        return "\n".join(out) + "\n"

    def _recursive(self, section: Page) -> list[Page]:
        out, stack, seen = [], [section], set()
        while stack:
            s = stack.pop()
            for x in s.pages:
                if id(x) in seen:
                    continue
                seen.add(id(x))
                if x.kind == "page":
                    out.append(x)
                elif x.kind == "section":
                    stack.append(x)
        return out

    def sitemap(self) -> str:
        base = self.config.base_url.rstrip("/")
        out = ['<?xml version="1.0" encoding="utf-8" standalone="yes"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for p in sorted(self.pages, key=lambda x: x.path):
            if not p.rendered or not p.in_sitemap or p.draft or p.output == "/404.html":
                continue
            if self.by_path.get(p.path) is not p and not p.output:
                continue
            out.append("  <url>")
            out.append(f"    <loc>{base}{p.url}</loc>")
            if p.date:
                out.append(f"    <lastmod>{p.date:%Y-%m-%d}</lastmod>")
            out.append("  </url>")
        out.append("</urlset>")
        return "\n".join(out) + "\n"

    def redirect(self, target: str) -> str:
        url = _html.escape(self.config.base_url.rstrip("/") + target)
        return (f'<!DOCTYPE html><html lang="{self.config.language}"><head><title>{url}</title>'
                f'<link rel="canonical" href="{url}"><meta charset="utf-8">'
                f'<meta http-equiv="refresh" content="0; url={url}"></head></html>\n')

    # -- the build ------------------------------------------------------------------------

    def build(self) -> Result:
        start = time.monotonic()
        if self.out.exists():
            for child in self.out.iterdir():
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
        self.out.mkdir(parents=True, exist_ok=True)
        self.env = self.make_env()
        self.collect()
        self.env.globals["site"] = self.view

        files = self._copy_tree(self.theme / "static")
        for plugin in self.plugins:
            files += self._copy_tree(plugin.static_dir())
        for plugin in self.plugins:
            hook = getattr(plugin, "write_assets", None)
            if hook:
                hook(self.ws, self)
            self.view.css.extend(plugin.site_css(self.ws, self))
        files += self._copy_tree(self.site_dir / "static")
        content_dir = self.site_dir / "content"
        for path in self.copy_files:
            rel = path.relative_to(content_dir).as_posix()
            self._write(rel, path.read_bytes(), binary=True)
            files += 1

        self.render_markdown()
        count = 0
        for p in self.pages:
            if not p.rendered or (self.by_path.get(p.path) is not p and not p.output):
                continue
            self._write(self.page_file(p), self.render_page(p))
            count += 1
            for alias in p.params.get("aliases") or []:
                a = "/" + str(alias).strip("/") + "/"
                self._write(a.strip("/") + "/index.html", self.redirect(p.url))
            if p.kind in ("home", "section", "taxonomy", "term"):
                self._write(p.path.strip("/") + "/index.xml" if p.path != "/" else "index.xml", self.feed(p))
        if not self.output_exists("404.html"):
            try:
                t = self.env.get_template("404.html")
                self._write("404.html", t.render(page=Page(kind="page", path="/404.html",
                                                            params={"title": "Page not found"}),
                                                 site=self.view))
                count += 1
            except TemplateNotFound:
                pass
        self._write("sitemap.xml", self.sitemap())
        if self.config.robots and not self.output_exists("robots.txt"):
            self._write("robots.txt", "User-agent: *\n")
        self.images.finish()
        if self.local:
            localize(self.out)
        return Result(out=self.out, pages=count, files=files,
                      seconds=time.monotonic() - start, warnings=list(self.warnings))


_ATTR = re.compile(r'(\b(?:href|src|action|poster)=")(/[^"]*)(")')
_SRCSET = re.compile(r'(\bsrcset=")([^"]*)(")')
_CSSURL = re.compile(r'(url\(\s*["\']?)(/[^)"\']*)(["\']?\s*\))')
_REFRESH = re.compile(r'(content="0; url=)(/[^"]*)(")')


def _relative(target: str, here: str, out: Path) -> str:
    """target ("/a/b/") as seen from the folder `here` (relative to out)."""
    if target.startswith("//"):
        return target
    cut = min([i for i in (target.find("#"), target.find("?")) if i >= 0], default=len(target))
    path, rest = target[:cut], target[cut:]
    rel = path.lstrip("/")
    if path.endswith("/") or (out / rel).is_dir():
        rel = (rel.rstrip("/") + "/index.html").lstrip("/")
    return os.path.relpath(out / rel, out / here).replace(os.sep, "/") + rest


def localize(out: Path) -> None:
    """Rewrite root-relative links so the site opens straight from disk."""
    for path in out.rglob("*"):
        if path.suffix not in (".html", ".css", ".xml") or not path.is_file():
            continue
        here = path.parent.relative_to(out).as_posix()
        text = path.read_text(encoding="utf-8")
        fix = lambda m: m.group(1) + _relative(m.group(2), here, out) + m.group(3)  # noqa: E731

        def srcset(m):
            parts = []
            for entry in m.group(2).split(","):
                bits = entry.strip().split(" ", 1)
                if bits and bits[0].startswith("/"):
                    bits[0] = _relative(bits[0], here, out)
                parts.append(" ".join(bits))
            return m.group(1) + ", ".join(parts) + m.group(3)
        new = _CSSURL.sub(fix, text)
        if path.suffix == ".html":
            new = _REFRESH.sub(fix, _SRCSET.sub(srcset, _ATTR.sub(fix, new)))
        if new != text:
            path.write_text(new, encoding="utf-8")


def build(ws, preview: bool = False, out: Optional[Path] = None) -> Result:
    return Builder(ws, preview=preview, out=out).build()
