"""Website: a Pressroom site in site/. This starts one and keeps it in step with the business; Pressroom
builds, previews and publishes it."""

from __future__ import annotations

from .. import Plugin, Panel


class WebsitePlugin(Plugin):
    id = 'site'
    name = 'Website'
    summary = 'Pages, news and the catalog as a website, which Pressroom builds, previews and publishes.'
    glyph = 'globe'

    def initialise(self, ws) -> None:
        from indevlin.conduits.common.frontmatter import DocFile

        site = ws.site_dir
        (site / 'static' / 'images').mkdir(parents=True, exist_ok=True)
        content = site / 'content'
        ws.start_site()
        if not (content / '_index.md').exists():
            DocFile(content / '_index.md', {'title': ws.profile.name}, f'Welcome to {ws.profile.name}.').write()
            DocFile(content / 'about.md', {'title': 'About'}, 'Tell visitors who you are.').write()
            DocFile(content / 'news' / '_index.md', {'title': 'News'}).write()
        if not (ws.root / '.gitignore').exists():
            (ws.root / '.gitignore').write_text('build/\ndist/\nsecrets/\n', encoding='utf-8')

    def checks(self, ws) -> list[str]:
        from ... import handoff

        if not handoff.pressroom():
            return [handoff.MISSING]
        lines: list[str] = []
        try:
            handoff.run(ws, handoff.commands.check(handoff.site(ws)), lines.append)
        except OSError as exc:
            return [f'the website cannot be checked: {exc}']
        return [x.strip().lstrip('!').strip() for x in lines if x.strip().startswith('!')]

    def panels(self) -> list[Panel]:
        def factory(ws, window):
            from ...gui.website import WebsitePanel

            return WebsitePanel(ws, window)

        return [Panel('website', 'Website', 'globe', factory, 'Website', 10, 'Open it in Pressroom, preview it, publish it')]


PLUGIN = WebsitePlugin()
