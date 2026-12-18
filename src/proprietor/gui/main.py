"""The main window: Pressroom's frame and website panels, with this application's own around them."""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from pressroom import api
from pressroom.gui import threads
from pressroom.gui.shell import Shell
from pressroom.gui.style import ACCENT, icon, start
from pressroom.gui.widgets import button, card, empty, hbox, label, scroll, warn

from .. import __version__
from ..help import books
from ..legal import DISCLAIMER
from ..identity import APP_ID, NAME, ORG, ORG_DOMAIN
from ..plugins import ALWAYS, registry
from ..settings import Settings
from ..workspace import Workspace, WorkspaceError

#: The sidebar, top to bottom. Pressroom's panels not named here go under Website as it adds them.
SELL, WEBSITE, BUSINESS = 'Sell', 'Website', 'Business'
PLACED = {'catalog': (SELL, 30), 'brand': (BUSINESS, 20)}


def outline(ws: Workspace) -> list[tuple[str, list[api.Panel]]]:
    """(heading, panels) for what a business has turned on."""
    groups: dict[str, list[tuple[int, api.Panel]]] = {'': [], SELL: [], WEBSITE: [], BUSINESS: []}
    groups[''].append((0, api.Panel('home', 'Home', 'home', Dashboard, summary='What needs doing')))
    for p in api.panels(ws):
        if p.id in PLACED:
            heading, order = PLACED[p.id]
            groups[heading].append((order, p))
        elif ws.has_site:
            groups[WEBSITE].append((p.order, p))
    for plugin in ws.plugins():
        for p in plugin.panels() if hasattr(plugin, 'panels') else []:
            groups.setdefault(p.group, []).append((p.order, p))

    def made(module: str, name: str):
        def factory(ws, window):
            from importlib import import_module

            return getattr(import_module(f'.{module}', __package__), name)(ws, window)

        return factory

    groups[BUSINESS] += [
        (10, api.Panel('business', 'Details and billing', 'briefcase', made('business_panel', 'BusinessPanel'), summary='Name, address, tax and payment')),
        (90, api.Panel('features', 'Features', 'sliders', Features, summary='Turn the website, catalog and orders on or off')),
    ]
    return [(heading, [p for _, p in sorted(found, key=lambda x: x[0])]) for heading, found in groups.items() if found]


class Dashboard(QWidget):
    """Home: what is open, the common first steps, and anything wrong."""

    def __init__(self, ws: Workspace, window: MainWindow):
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

    def part(self, title: str) -> QVBoxLayout:
        box = card()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(18, 12, 18, 16)
        lay.addWidget(label(title, 'section'))
        self.lay.addWidget(box)
        return lay

    def refresh(self) -> None:
        empty(self.lay)
        ws, go = self.ws, self.window.go
        self.lay.addWidget(label(ws.display(), 'title'))
        self.lay.addWidget(label(str(ws.root), 'subtitle'))
        quick = []
        if ws.enabled('documents'):
            quick += [('Start an order', 'receipt', lambda: go('orders', 'new')), ('Add a customer', 'users', lambda: go('customers', 'new'))]
        if ws.enabled('catalog'):
            quick.append(('Add to the catalog', 'store', lambda: go('catalog', 'new')))
        if ws.has_site:
            quick.append(('Write a news post', 'newspaper', lambda: go('news', 'new')))
        if quick:
            self.part('Start something').addLayout(hbox(*(button(t, g, on_click=lambda _=False, f=f: f()) for t, g, f in quick), None))
        if ws.enabled('documents'):
            self.open_orders(self.part('Open orders'))
        if ws.has_site:
            self.website(self.part('Website'))
        self.health = label('Looking things over…', 'hint', wrap=True)
        self.part('Checks').addWidget(self.health)
        self.lay.addStretch(1)
        threads.start(self, lambda _job: checks(ws), on_done=self.show_checks)

    def open_orders(self, lay) -> None:
        from ..plugins.documents import orders
        from ..records.models import STATUS_LABELS
        from ..records.totals import compute

        found = [o for o in orders(self.ws) if o.status not in ('completed', 'canceled')]
        money = self.ws.profile.currency_symbol
        shown = 0
        for o in sorted(found, key=lambda o: (o.due or dt.date.max, o.opened or dt.date.min))[:8]:
            late = f'   late since {o.due:%d %b}' if o.due and o.due < dt.date.today() else f'   due {o.due:%d %b}' if o.due else ''
            try:
                t = compute(o)
                owed_text = f'   {t.grand_total.format(money)}' if o.status == 'quote' else f'   {t.balance.format(money)} to pay'
            except Exception:
                owed_text = ''
            text = f'{o.title or o.id}   {o.customer.name or "no customer"}   {STATUS_LABELS[o.status]}{owed_text}{late}'
            lay.addWidget(button(text, 'receipt', 'link', on_click=lambda _=False, p=o.path: self.window.go('orders', f'open:{p}')), 0, Qt.AlignLeft)
            shown += 1
        if len(found) > shown:
            lay.addWidget(button(f'and {len(found) - shown} more', '', 'link', on_click=lambda: self.window.go('orders')), 0, Qt.AlignLeft)
        if not found:
            lay.addWidget(label('None.', 'hint'))

    def website(self, lay) -> None:
        from pressroom.admin.ops import OpError, Ops
        from pressroom.schedule import human

        try:
            ops = Ops(self.ws.root.name, self.ws)
            states = [i for i in ops.items()]
            coming = sorted((i for i in states if i.state == 'scheduled'), key=lambda i: i.publish)
            drafts = sum(i.state == 'draft' for i in states)
            lines = [ops.site.base_url]
            lines += [f'Next: {i.title}, {human(i.publish, ops.tz)}' for i in coming[:3]]
            lines += [f'{drafts} draft(s)'] if drafts else []
        except (OpError, OSError, ValueError) as exc:
            lines = [str(exc)]
        lay.addWidget(label('\n'.join(lines), 'hint', wrap=True))
        lay.addLayout(hbox(button('Preview', 'eye', on_click=lambda: self.window.preview()), button('Publish…', 'upload', on_click=lambda: self.window.publish()), None))

    def show_checks(self, found) -> None:
        if isinstance(found, BaseException):
            self.health.setText(str(found))
        else:
            self.health.setText('\n'.join(f'•  {x}' for x in found) or 'Nothing wrong.')


def checks(ws: Workspace) -> list[str]:
    return [f'{p.name}: {problem}' for p in ws.plugins() for problem in p.checks(ws)]


class Features(QWidget):
    """What this business uses."""

    def __init__(self, ws: Workspace, window: MainWindow):
        super().__init__()
        self.ws, self.window = ws, window
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(10)
        lay.addWidget(label('Features', 'title'))
        lay.addWidget(label('Turn on what this business needs. Turning one off hides it and deletes nothing.', 'subtitle', wrap=True))
        self.boxes: dict[str, QCheckBox] = {}
        for p in registry().all():
            if p.id in ALWAYS:
                continue
            c = card()
            cl = QHBoxLayout(c)
            cl.setContentsMargins(16, 12, 16, 12)
            picture = QLabel()
            picture.setPixmap(icon(p.glyph, ACCENT, 28).pixmap(28, 28))
            cl.addWidget(picture)
            col = QVBoxLayout()
            col.addWidget(label(p.name, 'section'))
            col.addWidget(label(p.summary, 'hint', wrap=True))
            cl.addLayout(col, 1)
            box = QCheckBox('On')
            box.setChecked(ws.enabled(p.id))
            box.clicked.connect(lambda on, pid=p.id: self.toggle(pid, on))
            self.boxes[p.id] = box
            cl.addWidget(box)
            lay.addWidget(c)
        lay.addStretch(1)

    def toggle(self, pid: str, on: bool) -> None:
        wanted = [p for p in self.ws.profile.plugins if p != pid]
        if on:
            wanted += [pid, *(d for d in registry().get(pid).requires if d not in wanted)]
        self.ws.profile.plugins = [p.id for p in registry().all() if p.id in wanted] + [p for p in wanted if registry().get(p) is None]
        self.ws.save()
        for p in self.ws.plugins():
            p.initialise(self.ws)
        QTimer.singleShot(0, self.window, lambda: self.window.open_folder(self.ws.root, 'features'))


class MainWindow(Shell):
    NAME = NAME
    ABOUT = f'Orders, documents, a catalog and a website for small businesses.\n{ORG}, LLC · {ORG_DOMAIN}'
    VERSION = __version__
    DISCLAIMER = DISCLAIMER
    ORG = ORG

    def __init__(self):
        self.settings = Settings.load()
        super().__init__()

    def welcome(self) -> QWidget:
        page = QWidget()
        page.setObjectName('page')
        outer = QVBoxLayout(page)
        outer.setContentsMargins(60, 50, 60, 40)
        outer.addWidget(label(NAME, 'title'))
        outer.addWidget(label('Orders and invoices, a catalog, a website, and the brand they share: one folder for each business.', 'subtitle', wrap=True))
        outer.addSpacing(20)
        row = QHBoxLayout()
        for title, text, glyph, fn in (
            ('New business', 'A folder for a business or a personal brand, with the features you choose.', 'plus', self.new_workspace),
            ('Open a business', 'A folder that has a business.toml in it.', 'folder-open', self.open_dialog),
        ):
            box = card()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(20, 16, 20, 18)
            lay.addWidget(label(title, 'section'))
            lay.addWidget(label(text, 'hint', wrap=True))
            lay.addStretch(1)
            lay.addWidget(button(title, glyph, 'primary', on_click=lambda _=False, f=fn: f()), 0, Qt.AlignLeft)
            box.setMinimumHeight(140)
            row.addWidget(box)
        outer.addLayout(row)
        outer.addSpacing(20)
        known = self.known()
        if known:
            outer.addWidget(label('Your businesses', 'section'))
        for name, folder in known[:10]:
            outer.addWidget(button(f'{name}   {folder}', 'briefcase', 'link', on_click=lambda _=False, f=folder: self.open_folder(f)), 0, Qt.AlignLeft)
        outer.addStretch(1)
        return page

    def known(self) -> list[tuple[str, Path]]:
        out = []
        for folder in map(Path, self.settings.workspaces):
            try:
                out.append((Workspace.open(folder).display(), folder))
            except WorkspaceError:
                continue
        return out

    # ── what the frame asks for ──────────────────────────────────────────────────────────

    def groups(self, ws):
        return outline(ws)

    def has_site(self) -> bool:
        return self.host is not None and self.host.has_site

    def title(self, ws) -> str:
        return ws.display()

    def books(self) -> list:
        return books()

    def file_menu(self) -> list:
        return [('New business…', 'Ctrl+N', self.new_workspace), ('Open a business…', 'Ctrl+O', self.open_dialog), ('Show its folder', '', self.show_folder)]

    def more_menus(self) -> list:
        ws = self.host
        if ws is None:
            return []
        menus = []
        if ws.enabled('documents'):
            menus.append(('&Orders', [
                ('Start an order…', 'Ctrl+Shift+O', lambda: self.go('orders', 'new')), ('Add a customer', '', lambda: self.go('customers', 'new')), None,
                ('Show the documents', '', lambda: self.show_folder(ws.documents_dir if ws.documents_dir.is_dir() else ws.root)),
            ]))
        menus.append(('&Business', [(p.title, '', lambda i=p.id: self.go(i)) for heading, panels in outline(ws) if heading == BUSINESS for p in panels]))
        return menus

    def switch_menu(self, menu) -> None:
        for name, folder in self.known():
            if folder != self.host.root:
                menu.addAction(name, lambda f=folder: self.open_folder(f))
        if menu.actions():
            menu.addSeparator()
        menu.addAction('Open a business…', self.open_dialog)
        menu.addAction('New business…', self.new_workspace)

    # ── businesses ───────────────────────────────────────────────────────────────────────

    def open_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, 'Open a business', str(Path.home()))
        if folder:
            self.open_folder(Path(folder))

    def new_workspace(self) -> None:
        from .new_workspace import NewWorkspaceDialog

        dlg = NewWorkspaceDialog(self)
        if dlg.exec() and dlg.created:
            self.open_folder(dlg.created)

    def open_folder(self, folder: Path, panel: str = 'home') -> bool:
        if not self.ready_to_leave():
            return False
        try:
            ws = Workspace.open(folder)
            ws.config()
        except (WorkspaceError, OSError, ValueError) as exc:
            warn(self, 'It cannot be opened', str(exc))
            return False
        self.settings.remember(ws.root)
        self.open_host(ws, panel)
        return True


def run(folder: str = '') -> int:
    app = start(sys.argv[:1], NAME, APP_ID)
    app.setOrganizationName(ORG)
    app.setOrganizationDomain(ORG_DOMAIN)
    app.setWindowIcon(icon('briefcase', ACCENT, 64))
    window = MainWindow()
    last = folder or window.settings.last
    if last and Workspace.is_workspace(Path(last)):
        window.open_folder(Path(last))
    window.show()
    return app.exec()
