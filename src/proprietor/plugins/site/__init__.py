"""Website: everything in it is Pressroom's. This makes a first site and checks that one builds."""

from __future__ import annotations

from .. import Plugin


class WebsitePlugin(Plugin):
    id = 'site'
    name = 'Website'
    summary = 'Pages, news and the catalog as a fast static website you can preview and publish.'
    glyph = 'globe'

    def initialise(self, ws) -> None:
        from pressroom.config import SITE_FILE, MenuItem, SiteConfig
        from pressroom.docfile import DocFile

        site = ws.site_dir
        (site / 'static' / 'images').mkdir(parents=True, exist_ok=True)
        content = site / 'content'
        if not (site / SITE_FILE).exists():
            SiteConfig(
                title=ws.profile.name,
                base_url=ws.profile.website or 'https://example.com/',
                menu=[MenuItem('Home', '/'), MenuItem('News', '/news/'), MenuItem('About', '/about/')],
            ).save(site / SITE_FILE)
        if not (content / '_index.md').exists():
            DocFile(content / '_index.md', {'title': ws.profile.name}, f'Welcome to {ws.profile.name}.').write()
            DocFile(content / 'about.md', {'title': 'About'}, 'Tell visitors who you are.').write()
            DocFile(content / 'news' / '_index.md', {'title': 'News'}).write()
        if not (ws.root / '.gitignore').exists():
            (ws.root / '.gitignore').write_text('build/\ndist/\nsecrets/\n', encoding='utf-8')

    def checks(self, ws) -> list[str]:
        from pressroom.build import Builder

        try:
            return Builder(ws, preview=True, out=ws.build_dir / 'check').build().warnings
        except Exception as exc:  # any fault in a page or a template is the answer, not an error
            return [f'the website cannot be built: {exc}']


PLUGIN = WebsitePlugin()
