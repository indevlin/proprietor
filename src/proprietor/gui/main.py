"""The main window."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QMainWindow, QMenu, QPlainTextEdit, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import __version__
from ..identity import APP_ID, NAME, ORG, ORG_DOMAIN
from ..settings import Settings
from ..workspace import Workspace, WorkspaceError
from .style import ACCENT, STYLESHEET, icon
from .widgets import button, card, hbox, label, warn


class Worker(QObject):
    """Runs a function off the window's thread; reports lines and the result."""

    line = Signal(str)
    done = Signal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            result = self.fn(self.line.emit)
        except Exception as exc:  # shown to the user, not raised
            self.line.emit(f"Something went wrong: {exc}")
            result = exc
        self.done.emit(result)


def run_in_thread(parent, fn, on_line=None, on_done=None):
    thread = QThread(parent)
    worker = Worker(fn)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    if on_line:
        worker.line.connect(on_line)
    worker.done.connect(lambda r: (on_done(r) if on_done else None, thread.quit()))
    thread.finished.connect(worker.deleteLater)
    thread.start()
    parent._threads = getattr(parent, "_threads", []) + [(thread, worker)]
    return thread


class LogDialog(QDialog):
    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 360)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.close_btn = button("Close", role="primary", on_click=self.accept)
        self.close_btn.setEnabled(False)
        lay = QVBoxLayout(self)
        lay.addWidget(self.text)
        lay.addLayout(hbox(None, self.close_btn))

    def add(self, line: str) -> None:
        self.text.appendPlainText(line)

    def finish(self) -> None:
        self.close_btn.setEnabled(True)


class Welcome(QWidget):
    """Shown when no business is open."""

    def __init__(self, window: "MainWindow"):
        super().__init__()
        self.setObjectName("page")
        self.window = window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(60, 50, 60, 40)
        outer.addWidget(label(f"Welcome to {NAME}", "title"))
        outer.addWidget(label("Your business in one place: your website, your products, your orders and invoices, "
                              "and the brand that ties them together.", "subtitle", wrap=True))
        outer.addSpacing(24)
        row = QHBoxLayout()
        for title, text, glyph, fn in (
                ("Start a new business", "Set up a folder for a business or a personal brand. "
                 "You choose which features you need; you can change them later.", "plus", window.new_workspace),
                ("Open a business", "Already have a business folder? Open it here.", "folder-open", window.open_dialog)):
            c = card()
            lay = QVBoxLayout(c)
            lay.setContentsMargins(20, 18, 20, 18)
            lay.addWidget(label(title, "section"))
            lay.addWidget(label(text, "hint", wrap=True))
            lay.addStretch(1)
            lay.addWidget(button(title.split(" a ")[0] if " a " in title else title, glyph, "primary", on_click=fn), 0, Qt.AlignLeft)
            c.setMinimumHeight(150)
            row.addWidget(c)
        outer.addLayout(row)
        outer.addSpacing(24)
        self.recent_box = QVBoxLayout()
        outer.addLayout(self.recent_box)
        outer.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        while self.recent_box.count():
            item = self.recent_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        recent = [w for w in Settings.load().workspaces if Workspace.is_workspace(Path(w))]
        if not recent:
            return
        self.recent_box.addWidget(label("Recent", "section"))
        for folder in recent[:8]:
            try:
                name = Workspace.open(Path(folder)).display()
            except WorkspaceError:
                continue
            b = button(f"{name}   —   {folder}", "briefcase", "link", on_click=lambda _=False, f=folder: self.window.open_workspace(Path(f)))
            self.recent_box.addWidget(b, 0, Qt.AlignLeft)


class Dashboard(QWidget):
    """The Home page of a business."""

    def __init__(self, ws: Workspace, window: "MainWindow"):
        super().__init__()
        self.ws = ws
        self.window = window
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(14)
        lay.addWidget(label(ws.display(), "title"))
        kind = "Personal brand" if ws.profile.kind == "personal" else "Business"
        lay.addWidget(label(f"{kind} · {ws.root}", "subtitle", wrap=True))

        actions = card()
        al = QVBoxLayout(actions)
        al.setContentsMargins(18, 14, 18, 16)
        al.addWidget(label("What would you like to do?", "section"))
        grid = QHBoxLayout()
        grid.setSpacing(10)
        quick = []
        if ws.enabled("site"):
            quick += [("Write a news post", "newspaper", lambda: window.go("news", "new")),
                      ("Edit a page", "file-text", lambda: window.go("pages"))]
        if ws.enabled("software"):
            quick.append(("Add software", "app", lambda: window.go("software", "new")))
        if ws.enabled("catalog"):
            quick.append(("Add a product", "store", lambda: window.go("products", "new")))
        if ws.enabled("documents"):
            quick.append(("Start an order", "receipt", lambda: window.go("orders", "new")))
        for text, glyph, fn in quick:
            grid.addWidget(button(text, glyph, on_click=fn))
        grid.addStretch(1)
        al.addLayout(grid)
        lay.addWidget(actions)

        if ws.enabled("site"):
            site = card()
            sl = QVBoxLayout(site)
            sl.setContentsMargins(18, 14, 18, 16)
            sl.addWidget(label("Your website", "section"))
            from ..site.config import SiteConfig
            try:
                cfg = SiteConfig.load(ws.site_dir / "site.toml")
                addr = cfg.base_url
            except Exception:
                addr = "(not set up yet)"
            sl.addWidget(label(f"Published at {addr}", "hint"))
            sl.addLayout(hbox(button("Preview in browser", "eye", on_click=window.preview),
                              button("Publish", "upload", "primary", on_click=window.publish), None))
            lay.addWidget(site)

        self.health = card()
        hl = QVBoxLayout(self.health)
        hl.setContentsMargins(18, 14, 18, 16)
        hl.addWidget(label("Checks", "section"))
        self.health_text = label("Looking things over…", "hint", wrap=True)
        hl.addWidget(self.health_text)
        lay.addWidget(self.health)
        lay.addStretch(1)
        QTimer.singleShot(200, self.run_checks)

    def run_checks(self) -> None:
        def work(_emit):
            issues = []
            for p in self.ws.plugins():
                if p.id == "site":
                    continue
                issues += [f"{p.name}: {i}" for i in p.checks(self.ws)]
            return issues

        def show(issues):
            if isinstance(issues, Exception):
                self.health_text.setText(str(issues))
            elif issues:
                self.health_text.setText("A few things to look at:\n• " + "\n• ".join(issues))
            else:
                self.health_text.setText("Everything looks good.")
        run_in_thread(self, work, on_done=show)


class Features(QWidget):
    """Turn plugins on and off for this business."""

    def __init__(self, ws: Workspace, window: "MainWindow"):
        super().__init__()
        from ..plugins import registry
        self.ws = ws
        self.window = window
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.addWidget(label("Features", "title"))
        lay.addWidget(label("Turn on what this business needs. Turning a feature off hides it; "
                            "nothing is deleted.", "subtitle", wrap=True))
        lay.addSpacing(8)
        from PySide6.QtWidgets import QCheckBox
        for p in registry().all():
            c = card()
            cl = QHBoxLayout(c)
            cl.setContentsMargins(16, 12, 16, 12)
            ic = QLabel()
            ic.setPixmap(icon(p.glyph, ACCENT, 28).pixmap(28, 28))
            cl.addWidget(ic)
            col = QVBoxLayout()
            col.addWidget(label(p.name, "section"))
            col.addWidget(label(p.summary, "hint", wrap=True))
            if p.requires:
                col.addWidget(label("Needs: " + ", ".join(registry().get(r).name for r in p.requires if registry().get(r)), "hint"))
            cl.addLayout(col, 1)
            box = QCheckBox("On")
            box.setChecked(p.id in ws.profile.plugins)
            box.toggled.connect(lambda on, pid=p.id: self.toggle(pid, on))
            cl.addWidget(box)
            lay.addWidget(c)
        lay.addStretch(1)

    def toggle(self, pid: str, on: bool) -> None:
        from ..plugins import registry
        plugins = self.ws.profile.plugins
        if on and pid not in plugins:
            plugins.append(pid)
            for dep in registry().get(pid).requires:
                if dep not in plugins:
                    plugins.append(dep)
        elif not on and pid in plugins:
            plugins.remove(pid)
        self.ws.save()
        for p in self.ws.plugins():
            p.initialise(self.ws)
        QTimer.singleShot(0, lambda: self.window.open_workspace(self.ws.root, page="features"))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(NAME)
        self.resize(1240, 820)
        self.setMinimumSize(980, 640)
        self.ws: Optional[Workspace] = None
        self.preview_server = None
        self.settings = Settings.load()
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.welcome = Welcome(self)
        self.stack.addWidget(self.welcome)
        self._menu()
        last = self.settings.last
        if last and Workspace.is_workspace(Path(last)):
            self.open_workspace(Path(last))

    # -- menus ---------------------------------------------------------------------

    def _menu(self) -> None:
        m = self.menuBar().addMenu("&File")
        for text, key, fn in (("New business…", "Ctrl+N", self.new_workspace),
                              ("Open business…", "Ctrl+O", self.open_dialog),
                              ("Show folder", None, self.show_folder),
                              (None, None, None),
                              ("Quit", "Ctrl+Q", self.close)):
            if text is None:
                m.addSeparator()
                continue
            a = QAction(text, self)
            if key:
                a.setShortcut(QKeySequence(key))
            a.triggered.connect(fn)
            m.addAction(a)
        h = self.menuBar().addMenu("&Help")
        about = QAction(f"About {NAME}", self)
        about.triggered.connect(lambda: warn(self, f"About {NAME}",
                                             f"{NAME} {__version__}\n\nSmall-business management.\n{ORG} · {ORG_DOMAIN}"))
        h.addAction(about)

    # -- workspaces -------------------------------------------------------------------

    def open_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Open a business folder", str(Path.home()))
        if folder:
            if not Workspace.is_workspace(Path(folder)):
                warn(self, "Not a business folder", "That folder has no business.toml. "
                     "Choose a business folder, or start a new business.")
                return
            self.open_workspace(Path(folder))

    def new_workspace(self) -> None:
        from .new_workspace import NewWorkspaceDialog
        dlg = NewWorkspaceDialog(self)
        if dlg.exec() and dlg.created:
            self.open_workspace(dlg.created)

    def show_folder(self) -> None:
        if self.ws:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.ws.root)))

    def open_workspace(self, folder: Path, page: str = "home") -> None:
        try:
            ws = Workspace.open(folder)
        except WorkspaceError as exc:
            warn(self, "Could not open", str(exc))
            return
        self.stop_preview()
        self.ws = ws
        self.settings.remember(ws.root)
        self.setWindowTitle(f"{ws.display()} — {NAME}")
        old = self.stack.widget(1) if self.stack.count() > 1 else None
        shell = self._shell(ws)
        if old is not None:
            self.stack.removeWidget(old)
            old.deleteLater()
        self.stack.addWidget(shell)
        self.stack.setCurrentWidget(shell)
        self.go(page)

    def _shell(self, ws: Workspace) -> QWidget:
        shell = QWidget()
        lay = QHBoxLayout(shell)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(230)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 16, 12, 12)
        sl.setSpacing(2)
        switch = QPushButton(ws.display())
        switch.setProperty("role", "nav")
        switch.setStyleSheet("font-weight:600;font-size:11pt;")
        from PySide6.QtGui import QFont, QFontMetrics
        f = QFont(switch.font())
        f.setPointSizeF(11)
        f.setBold(True)
        switch.setText(QFontMetrics(f).elidedText(ws.display(), Qt.ElideRight, 150))
        switch.setToolTip(f"{ws.display()} — switch business")
        switch.setIcon(icon("briefcase", ACCENT, 20))
        menu = QMenu(switch)
        for folder in self.settings.workspaces[:10]:
            if folder != str(ws.root) and Workspace.is_workspace(Path(folder)):
                try:
                    name = Workspace.open(Path(folder)).display()
                except WorkspaceError:
                    continue
                menu.addAction(name, lambda f=folder: self.open_workspace(Path(f)))
        menu.addSeparator()
        menu.addAction("Open another…", self.open_dialog)
        menu.addAction("Start a new business…", self.new_workspace)
        switch.setMenu(menu)
        sl.addWidget(switch)
        sl.addSpacing(10)

        self.pages = QStackedWidget()
        self.pages.setObjectName("page")
        self.nav = QButtonGroup(self)
        self.nav.setExclusive(True)
        self.panel_index: dict[str, int] = {}
        self.factories: dict[str, object] = {}
        entries = [("home", "Home", "home", lambda w, win: Dashboard(w, win), 0)]
        for p in ws.plugins():
            for panel in p.panels():
                entries.append((panel.id, panel.title, panel.glyph, panel.factory, panel.order))
        from .business_panel import BusinessPanel
        entries.append(("business", "Business details", "building", lambda w, win: BusinessPanel(w, win), 90))
        entries.append(("features", "Features", "sliders", lambda w, win: Features(w, win), 95))
        entries.sort(key=lambda e: e[4])
        last_group = None
        for pid, title, glyph, factory, order in entries:
            group = order // 10
            if last_group is not None and group != last_group and order >= 70:
                sl.addSpacing(10)
            last_group = group
            b = QPushButton(title)
            b.setProperty("role", "nav")
            b.setCheckable(True)
            b.setIcon(icon(glyph, "#33413a", 18))
            b.setIconSize(QSize(18, 18))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=pid: self.go(i))
            self.nav.addButton(b)
            sl.addWidget(b)
            holder = QWidget()
            QVBoxLayout(holder).setContentsMargins(0, 0, 0, 0)
            self.panel_index[pid] = self.pages.addWidget(holder)
            self.factories[pid] = (factory, b)
        sl.addStretch(1)
        if ws.enabled("site"):
            self.preview_label = label("", "hint", wrap=True)
            sl.addWidget(self.preview_label)
            sl.addWidget(button("Preview site", "eye", on_click=self.preview))
            sl.addWidget(button("Publish", "upload", "primary", on_click=self.publish))
        lay.addWidget(side)
        lay.addWidget(self.pages, 1)
        return shell

    def go(self, page: str, action: str = "") -> None:
        if page not in self.panel_index:
            page = "home"
        idx = self.panel_index[page]
        holder = self.pages.widget(idx)
        factory, btn = self.factories[page]
        if holder.layout().count() == 0 or page == "home":
            while holder.layout().count():
                item = holder.layout().takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            holder.layout().addWidget(factory(self.ws, self))
        btn.setChecked(True)
        self.pages.setCurrentIndex(idx)
        panel = holder.layout().itemAt(0).widget()
        if action and hasattr(panel, "do"):
            QTimer.singleShot(0, lambda: panel.do(action))

    def refresh_panel(self, page: str) -> None:
        if page in self.panel_index:
            holder = self.pages.widget(self.panel_index[page])
            while holder.layout().count():
                item = holder.layout().takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

    # -- preview and publish -----------------------------------------------------------

    def preview(self) -> None:
        if self.ws is None:
            return
        from ..site.server import Preview
        if self.preview_server is None:
            def built(result, error):
                text = f"Preview: {('could not build — ' + str(error)) if error else 'up to date'}"
                QTimer.singleShot(0, lambda: self.preview_label.setText(text))
            try:
                self.preview_server = Preview(self.ws, port=1313, on_build=built).start()
            except Exception as exc:
                warn(self, "Preview", f"The preview could not start: {exc}")
                return
        QDesktopServices.openUrl(QUrl(self.preview_server.url))

    def stop_preview(self) -> None:
        if self.preview_server is not None:
            self.preview_server.stop()
            self.preview_server = None

    def publish(self) -> None:
        if self.ws is None:
            return
        from ..plugins.site import publish
        dlg = LogDialog(self, "Publishing your website")
        ws = self.ws
        run_in_thread(self, lambda emit: publish(ws, log=emit), on_line=dlg.add,
                      on_done=lambda code: (dlg.add("Done." if code == 0 else "Finished with problems."), dlg.finish()))
        dlg.exec()

    def closeEvent(self, event) -> None:
        self.stop_preview()
        super().closeEvent(event)


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(NAME)
    app.setOrganizationName(ORG)
    app.setOrganizationDomain(ORG_DOMAIN)
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    app.setWindowIcon(icon("briefcase", ACCENT, 64))
    win = MainWindow()
    win.show()
    return app.exec()
