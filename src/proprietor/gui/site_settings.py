"""Website settings: name and address, menu, home page, look, publishing."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView, QAbstractItemView)

from ..site.build import available_themes
from ..site.config import SITE_FILE, MenuItem, SiteConfig
from .widgets import Field, Header, button, card, hbox, label, scroll, warn


class SiteSettingsPanel(QWidget):
    def __init__(self, ws, window):
        super().__init__()
        self.ws = ws
        self.window = window
        self.cfg = SiteConfig.load(ws.site_dir / SITE_FILE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        self.save_btn = button("Save", "save", "primary", on_click=self.save)
        outer.addWidget(Header("Website", "How your site is named, laid out and published.", self.save_btn))
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setSpacing(10)

        self.title = QLineEdit(self.cfg.title)
        self.base = QLineEdit(self.cfg.base_url)
        self.tagline = QLineEdit(self.cfg.tagline)
        self.desc = QLineEdit(self.cfg.description)
        self.footer = QLineEdit(self.cfg.footer)
        self.notice = QLineEdit(self.cfg.notice)
        lay.addWidget(label("Name and address", "section"))
        lay.addLayout(hbox(Field("Site name", self.title), Field("Web address", self.base, "e.g. https://www.example.com/")))
        lay.addWidget(Field("Tagline", self.tagline, "A line above the home page text (on layouts that show it)"))
        lay.addWidget(Field("Description", self.desc, "One sentence about the site, for search engines"))
        lay.addWidget(Field("Footer", self.footer, "{Year} becomes the current year. Links in [text](address) form work."))
        lay.addWidget(Field("Footer notice", self.notice, "Optional small print under the footer"))

        lay.addWidget(label("Menu", "section"))
        self.menu = QTableWidget(0, 2)
        self.menu.setHorizontalHeaderLabels(["Label", "Goes to"])
        self.menu.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.menu.verticalHeader().setVisible(False)
        self.menu.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.menu.setMinimumHeight(200)
        for m in self.cfg.menu:
            self._menu_row(m.name, m.url)
        lay.addWidget(self.menu)
        lay.addLayout(hbox(button("Add item", "plus", on_click=lambda: self._menu_row("New", "/")),
                           button("Move up", "arrow-up", on_click=lambda: self._move(-1)),
                           button("Move down", "arrow-down", on_click=lambda: self._move(1)),
                           button("Remove", "trash", "danger", on_click=self._remove), None))

        lay.addWidget(label("Home page", "section"))
        lay.addWidget(label("Tick what the home page shows, and drag to reorder.", "hint"))
        self.blocks = QListWidget()
        self.blocks.setDragDropMode(QAbstractItemView.InternalMove)
        self.blocks.setMinimumHeight(220)
        offered = []
        for p in ws.plugins():
            offered += p.home_blocks()
        chosen = self.cfg.home or self._default_home()
        known = {b.id: b for b in offered}
        for bid in chosen + [b.id for b in offered if b.id not in chosen]:
            b = known.get(bid)
            if b is None:
                continue
            item = QListWidgetItem(f"{b.title} — {b.summary}")
            item.setData(Qt.UserRole, b.id)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if bid in chosen else Qt.Unchecked)
            self.blocks.addItem(item)
        lay.addWidget(self.blocks)

        lay.addWidget(label("Look", "section"))
        self.theme = QComboBox()
        self.theme.addItems(available_themes(ws.site_dir))
        self.theme.setCurrentText(self.cfg.theme)
        lay.addLayout(hbox(Field("Theme", self.theme, "Colours and fonts come from the Brand page."), None))

        lay.addWidget(label("Publishing", "section"))
        self.target = QLineEdit(str(self.cfg.deploy.get("target", "")))
        self.target.setPlaceholderText("user@server:/var/www/example.com/")
        self.chown = QLineEdit(str(self.cfg.deploy.get("chown", "")))
        self.chown.setPlaceholderText("optional, e.g. www-data:www-data")
        lay.addWidget(Field("Publish to", self.target, "Your web server, in the form rsync and ssh use. "
                                                         "Publishing copies the finished site there."))
        lay.addWidget(Field("File owner on the server", self.chown))
        lay.addStretch(1)
        outer.addWidget(scroll(body), 1)
        self.status = label("", "hint")
        outer.addLayout(hbox(self.status, None))

    def _default_home(self) -> list[str]:
        on = {p.id for p in self.ws.plugins()}
        if "software" in on:
            return ["hero", "new_releases", "news", "software", "software_filters"]
        if "catalog" in on:
            return ["intro", "catalog_featured", "news"]
        return ["intro", "news"]

    def _menu_row(self, name: str, url: str) -> None:
        r = self.menu.rowCount()
        self.menu.insertRow(r)
        self.menu.setItem(r, 0, QTableWidgetItem(name))
        self.menu.setItem(r, 1, QTableWidgetItem(url))

    def _move(self, delta: int) -> None:
        r = self.menu.currentRow()
        t = r + delta
        if r < 0 or t < 0 or t >= self.menu.rowCount():
            return
        for c in range(2):
            a, b = self.menu.takeItem(r, c), self.menu.takeItem(t, c)
            self.menu.setItem(r, c, b)
            self.menu.setItem(t, c, a)
        self.menu.setCurrentCell(t, 0)

    def _remove(self) -> None:
        if self.menu.currentRow() >= 0:
            self.menu.removeRow(self.menu.currentRow())

    def save(self) -> None:
        c = self.cfg
        c.title = self.title.text().strip()
        c.base_url = self.base.text().strip() or "/"
        if not c.base_url.endswith("/"):
            c.base_url += "/"
        c.tagline = self.tagline.text().strip()
        c.description = self.desc.text().strip()
        c.footer = self.footer.text().strip()
        c.notice = self.notice.text().strip()
        c.menu = [MenuItem(self.menu.item(r, 0).text().strip(), self.menu.item(r, 1).text().strip())
                  for r in range(self.menu.rowCount()) if self.menu.item(r, 0) and self.menu.item(r, 0).text().strip()]
        chosen = [self.blocks.item(i).data(Qt.UserRole) for i in range(self.blocks.count())
                  if self.blocks.item(i).checkState() == Qt.Checked]
        c.home = [] if chosen == self._default_home() else chosen
        c.theme = self.theme.currentText()
        deploy = dict(c.deploy)
        for key, w in (("target", self.target), ("chown", self.chown)):
            if w.text().strip():
                deploy[key] = w.text().strip()
            else:
                deploy.pop(key, None)
        c.deploy = deploy
        c.save()
        self.status.setText("Saved")
        QTimer.singleShot(2500, lambda: self.status.setText(""))
