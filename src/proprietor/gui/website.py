"""The website: what site.toml says about it, and Pressroom to write, preview, check and publish it."""

from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from indevlin.appkit.gui import programs as finder

from .. import handoff
from ..paths import config_dir
from .widgets import Header, button, card, confirm, hbox, label, scroll, warn


def pressroom(window) -> str:
    """Pressroom, found, or chosen by the user and remembered; '' when there is none."""
    return finder.ask(window, handoff.commands.PROGRAM, handoff.commands.TITLE, config_dir(), handoff.MISSING) or ''


def open_site(window, ws) -> None:
    """Pressroom's window on this business's site."""
    if pressroom(window):
        try:
            handoff.start(ws, handoff.commands.window(handoff.site(ws)))
        except OSError as exc:
            warn(window, 'Pressroom did not start', str(exc))


def preview(window, ws) -> None:
    """Pressroom's preview, opened in the browser; it runs until the business is closed or the window is."""
    if not pressroom(window):
        return
    if window.server is not None and window.server.poll() is None:
        window.server.terminate()
    try:
        window.server = handoff.start(ws, handoff.commands.preview(handoff.site(ws)), own=False)
        window.statusBar().showMessage('The preview opens in the browser and follows changes until this business is closed', 8000)
    except OSError as exc:
        warn(window, 'The preview did not start', str(exc))


def publish(window, ws) -> None:
    cfg = ws.config()
    where = cfg.deploy.get('host') or cfg.deploy.get('ssh') or cfg.deploy.get('target')
    if not where:
        warn(window, 'Nowhere to publish to yet', 'Say where the site goes in Pressroom, in Site settings, under Publishing.')
        return
    if not pressroom(window) or not confirm(window, 'Publish', f'Put the site as it is now on {where}?\nIt is served at {cfg.base_url}', 'Publish'):
        return

    def work(say, ask):
        if handoff.run(ws, handoff.commands.publish(handoff.site(ws)), say):
            raise RuntimeError('The site was not published; the lines above say why.')

    window.job('Publish', work)


class WebsitePanel(QWidget):
    def __init__(self, ws, window):
        super().__init__()
        self.ws, self.window = ws, window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(32, 28, 32, 28)
        self.lay.setSpacing(14)
        outer.addWidget(scroll(body))
        self.refresh()

    def refresh(self) -> None:
        from .widgets import empty

        empty(self.lay)
        ws, cfg = self.ws, self.ws.sync_site()
        self.lay.addWidget(Header('Website', 'Pressroom writes, builds, previews and publishes it, from the site folder in this business.'))
        box = card()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(18, 12, 18, 16)
        bl.addWidget(label(cfg.title or ws.display(), 'section'))
        lines = [cfg.base_url, f'Theme: {cfg.theme}', str(ws.site_dir)]
        lines += [f'Publishes to {cfg.deploy.get("host") or cfg.deploy.get("ssh") or cfg.deploy.get("target")}'] if cfg.deploy else ['Not set up to publish yet']
        bl.addWidget(label('\n'.join(lines), 'hint', wrap=True))
        self.lay.addWidget(box)
        found = handoff.pressroom()
        if not found:
            self.lay.addWidget(label(handoff.MISSING, 'hint', wrap=True))
        self.lay.addLayout(
            hbox(
                button('Open in Pressroom', 'external-link', 'primary', on_click=lambda: open_site(self.window, ws)),
                button('Preview', 'eye', on_click=lambda: preview(self.window, ws)),
                button('Check', 'check', on_click=self.check),
                button('Publish…', 'upload', on_click=lambda: publish(self.window, ws)),
                None,
            )
        )
        self.lay.addWidget(label('Who the business is, and whether its brand and catalog are on the website, go into site.toml for Pressroom when they change here.', 'hint', wrap=True))
        self.lay.addStretch(1)

    def check(self) -> None:
        if pressroom(self.window):
            self.window.job('Check the website', lambda say, ask: handoff.run(self.ws, handoff.commands.check(handoff.site(self.ws)), say))


__all__ = ['WebsitePanel', 'open_site', 'preview', 'publish']
