"""Website: pages, news and the site build, preview and publish."""

from __future__ import annotations

import re
from pathlib import Path

from pressroom.deploy import publish

from .. import HomeBlock, Panel, Plugin


class SitePlugin(Plugin):
    id = "site"
    name = "Website"
    summary = "Pages and news, built into a fast static website you can preview and publish."
    glyph = "globe"
    requires = ("brand",)

    def initialise(self, ws) -> None:
        from pressroom.config import SITE_FILE, MenuItem, SiteConfig
        site = ws.site_dir
        (site / "content" / "news").mkdir(parents=True, exist_ok=True)
        (site / "static" / "images").mkdir(parents=True, exist_ok=True)
        if not (site / SITE_FILE).exists():
            cfg = SiteConfig(title=ws.profile.name, base_url=ws.profile.website or "https://example.com/",
                             menu=[MenuItem("Home", "/"), MenuItem("News", "/news/"), MenuItem("About", "/about/")])
            cfg.save(site / SITE_FILE)
        if not (site / "content" / "_index.md").exists():
            (site / "content" / "_index.md").write_text(
                f"---\ntitle: {ws.profile.name}\n---\n\nWelcome to {ws.profile.name}.\n", encoding="utf-8")
            (site / "content" / "about.md").write_text("---\ntitle: About\n---\n\nTell visitors who you are.\n", encoding="utf-8")
            (site / "content" / "news" / "_index.md").write_text("---\ntitle: News\n---\n", encoding="utf-8")
        gi = ws.root / ".gitignore"
        if not gi.exists():
            gi.write_text("build/\ndist/\nsecrets/\n", encoding="utf-8")

    def home_blocks(self) -> list[HomeBlock]:
        return [HomeBlock("hero", "Introduction (large)", "The site tagline and the home page text."),
                HomeBlock("intro", "Introduction", "The home page text."),
                HomeBlock("news", "Latest news", "The three newest news posts."),
                HomeBlock("news_summaries", "News with summaries", "The two newest posts with an excerpt."),
                HomeBlock("recent", "Recent pages", "The five newest pages anywhere on the site.")]

    def add_cli(self, sub) -> None:
        p = sub.add_parser("site", help="build, preview or publish the website")
        p.add_argument("action", choices=["build", "serve", "publish", "check"])
        p.add_argument("--port", type=int, default=1313)
        p.add_argument("--dry-run", action="store_true", help="publish: show what would change")
        p.add_argument("--local", action="store_true",
                       help="build: relative links, into dist/site-local/, to open from disk")
        p.set_defaults(func=_cli)
        n = sub.add_parser("new", help="create a page or news post")
        n.add_argument("what", choices=["page", "post"])
        n.add_argument("title")
        n.set_defaults(func=_cli_new)

    def panels(self) -> list[Panel]:
        def pages(ws, window):
            from ...gui.content import ContentPanel
            return ContentPanel(ws, window, mode="pages")

        def news(ws, window):
            from ...gui.content import ContentPanel
            return ContentPanel(ws, window, mode="news")

        def settings(ws, window):
            from ...gui.site_settings import SiteSettingsPanel
            return SiteSettingsPanel(ws, window)
        return [Panel("pages", "Pages", "file-text", pages, order=20),
                Panel("news", "News", "newspaper", news, order=21),
                Panel("website", "Website", "globe", settings, order=70)]

    def checks(self, ws) -> list[str]:
        from pressroom.build import Builder
        try:
            b = Builder(ws, preview=True, out=ws.build_dir / "check")
            r = b.build()
            return r.warnings
        except Exception as exc:
            return [f"site build failed: {exc}"]


def new_content(ws, what: str, title: str) -> Path:
    import datetime as dt
    from pressroom.content import urlize
    slug = urlize(re.sub(r"[^\w\s-]", "", title)) or "untitled"
    folder = ws.site_dir / "content" / ("news" if what == "post" else "")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slug}.md"
    n = 2
    while path.exists():
        path = folder / f"{slug}-{n}.md"
        n += 1
    fm = f'---\ntitle: "{title}"\n'
    if what == "post":
        fm += f"date: {dt.date.today().isoformat()}\ntags: []\n"
    fm += "draft: true\n---\n\n"
    path.write_text(fm, encoding="utf-8")
    return path


def _cli(args, ws) -> int:
    from pressroom.build import Builder
    if args.action == "build":
        r = Builder(ws, local=args.local).build()
        for w in r.warnings:
            print(f"  ! {w}")
        print(f"built {r.pages} pages, {r.files} files in {r.seconds:.2f}s -> {r.out}")
        if args.local:
            print(f"open {r.out / 'index.html'}")
        return 0
    if args.action == "check":
        issues = SitePlugin().checks(ws)
        for i in issues:
            print(f"  ! {i}")
        return 1 if issues else 0
    if args.action == "serve":
        from pressroom.preview import serve
        serve(ws, port=args.port)
        return 0
    return publish(ws, dry_run=args.dry_run)


def _cli_new(args, ws) -> int:
    print(new_content(ws, args.what, args.title))
    return 0


PLUGIN = SitePlugin()
