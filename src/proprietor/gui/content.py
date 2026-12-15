"""Pages and news: a list on the left, the writing on the right."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QCheckBox, QDateEdit, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QSplitter, QVBoxLayout, QWidget)

from pressroom.docfile import DocFile
from .widgets import ChipEditor, Field, Header, MarkdownEditor, button, confirm, hbox, label


class ContentPanel(QWidget):
    def __init__(self, ws, window, mode: str = "pages"):
        super().__init__()
        self.ws = ws
        self.window = window
        self.mode = mode
        self.content_dir = ws.site_dir / "content"
        self.current: DocFile | None = None
        self.dirty = False

        is_news = mode == "news"
        title = "News" if is_news else "Pages"
        sub = ("Posts appear newest first on your home page and in the News section."
               if is_news else "The pages of your website: home, about, contact and anything else.")
        self.new_btn = button("New post" if is_news else "New page", "plus", "primary", on_click=self.new)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.addWidget(Header(title, sub, self.new_btn))

        split = QSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search…")
        self.search.textChanged.connect(self.reload)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self._picked)
        ll.addWidget(self.search)
        ll.addWidget(self.list, 1)
        split.addWidget(left)

        self.editor = QWidget()
        el = QVBoxLayout(self.editor)
        el.setContentsMargins(8, 0, 0, 0)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Title")
        self.title.setStyleSheet("font-size: 15pt; font-weight: 600; padding: 8px;")
        self.title.textChanged.connect(self._mark)
        el.addWidget(self.title)
        meta = QHBoxLayout()
        self.date = QDateEdit()
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("MMMM d, yyyy")
        self.date.dateChanged.connect(self._mark)
        self.published = QCheckBox("Published")
        self.published.setToolTip("Unticked: a draft, shown only in the preview")
        self.published.toggled.connect(self._mark)
        self.path_label = label("", "hint")
        if is_news:
            meta.addWidget(label("Date", "hint"))
            meta.addWidget(self.date)
        meta.addWidget(self.published)
        meta.addStretch(1)
        meta.addWidget(self.path_label)
        el.addLayout(meta)
        self.tags = ChipEditor(placeholder="Add a tag…")
        self.tags.changed.connect(self._mark)
        self.description = QLineEdit()
        self.description.setPlaceholderText("One sentence that sums it up (search engines and link previews show it)")
        self.description.textChanged.connect(self._mark)
        el.addWidget(self.description)
        if is_news:
            el.addWidget(Field("Tags", self.tags))
        self.body = MarkdownEditor(ws.site_dir / "static", "news" if is_news else "")
        self.body.changed.connect(self._mark)
        el.addWidget(self.body, 1)
        self.save_btn = button("Save", "save", "primary", "Ctrl+S", on_click=self.save)
        self.delete_btn = button("Delete", "trash", "danger", on_click=self.delete)
        self.view_btn = button("View on site", "external-link", on_click=self.view)
        self.status = label("", "hint")
        el.addLayout(hbox(self.delete_btn, self.status, None, self.view_btn, self.save_btn))
        split.addWidget(self.editor)
        split.setSizes([300, 800])
        outer.addWidget(split, 1)
        from PySide6.QtGui import QKeySequence, QShortcut
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save)
        self.editor.setEnabled(False)
        self.reload()

    # -- list -----------------------------------------------------------------------

    def files(self) -> list[Path]:
        if not self.content_dir.is_dir():
            return []
        news = self.content_dir / "news"
        out = []
        for p in sorted(self.content_dir.rglob("*.md")):
            in_news = news in p.parents
            if self.mode == "news" and in_news and p.name != "_index.md":
                out.append(p)
            elif self.mode == "pages" and not in_news:
                out.append(p)
        return out

    def reload(self) -> None:
        keep = self.current.path if self.current else None
        self.list.blockSignals(True)
        self.list.clear()
        q = self.search.text().lower().strip()
        docs = []
        for p in self.files():
            try:
                d = DocFile.read(p)
            except Exception:
                continue
            title = str(d.data.get("title") or p.stem.replace("-", " ").title())
            if p.name == "_index.md":
                rel = p.parent.relative_to(self.content_dir)
                title = "Home page" if rel == Path(".") else f"{title}  (section)"
            if q and q not in title.lower() and q not in d.body.lower():
                continue
            docs.append((d, title))
        if self.mode == "news":
            docs.sort(key=lambda x: x[0].date or dt.date.min, reverse=True)
        else:
            docs.sort(key=lambda x: (x[0].path.name != "_index.md" or x[0].path.parent != self.content_dir, x[1].lower()))
        select = None
        for d, title in docs:
            draft = str(d.data.get("draft", "false")).lower() in ("true", "yes", "1")
            text = title + ("   · draft" if draft else "")
            if self.mode == "news" and d.date:
                text += f"\n{d.date:%B %d, %Y}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, str(d.path))
            if draft:
                item.setForeground(Qt.darkGray)
            self.list.addItem(item)
            if keep and d.path == keep:
                select = item
        self.list.blockSignals(False)
        if select:
            self.list.setCurrentItem(select)
        elif self.list.count() and self.current is None:
            self.list.setCurrentRow(0)

    def _picked(self, item, _prev) -> None:
        if item is None:
            return
        if self.dirty and self.current and not confirm(self, "Unsaved changes", "Leave without saving your changes?", "Leave"):
            self.list.blockSignals(True)
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.UserRole) == str(self.current.path):
                    self.list.setCurrentRow(i)
            self.list.blockSignals(False)
            return
        self.load(Path(item.data(Qt.UserRole)))

    # -- editing -----------------------------------------------------------------------

    def load(self, path: Path) -> None:
        d = DocFile.read(path)
        self.current = d
        for w in (self.title, self.date, self.published, self.description):
            w.blockSignals(True)
        self.title.setText(str(d.data.get("title") or ""))
        day = d.date or dt.date.today()
        self.date.setDate(QDate(day.year, day.month, day.day))
        self.published.setChecked(str(d.data.get("draft", "false")).lower() not in ("true", "yes", "1"))
        self.description.setText(str(d.data.get("description") or ""))
        self.tags.blockSignals(True)
        self.tags.set_values([str(t) for t in d.data.get("tags") or []])
        self.tags.blockSignals(False)
        for w in (self.title, self.date, self.published, self.description):
            w.blockSignals(False)
        self.body.set_text(d.body)
        self.path_label.setText(str(path.relative_to(self.ws.root)))
        self.editor.setEnabled(True)
        self.delete_btn.setEnabled(path.name != "_index.md")
        self.dirty = False
        self.status.setText("")

    def _mark(self, *_):
        if self.current is not None:
            self.dirty = True
            self.status.setText("Unsaved changes")

    def save(self) -> None:
        d = self.current
        if d is None:
            return
        d.data["title"] = self.title.text().strip() or d.data.get("title", "")
        if self.mode == "news":
            q = self.date.date()
            d.data["date"] = dt.date(q.year(), q.month(), q.day())
            d.set("tags", self.tags.values())
        d.set("description", self.description.text().strip())
        if self.published.isChecked():
            d.data.pop("draft", None)
        else:
            d.data["draft"] = True
        d.body = self.body.text()
        d.write()
        self.dirty = False
        self.status.setText("Saved")
        QTimer.singleShot(2500, lambda: self.status.setText("") if not self.dirty else None)
        self.reload()

    def new(self) -> None:
        from ..plugins.site import new_content
        title = "New post" if self.mode == "news" else "New page"
        path = new_content(self.ws, "post" if self.mode == "news" else "page", title)
        self.current = None
        self.reload()
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == str(path):
                self.list.setCurrentRow(i)
        self.title.setFocus()
        self.title.selectAll()

    def do(self, action: str) -> None:
        if action == "new":
            self.new()

    def delete(self) -> None:
        if self.current and confirm(self, "Delete", f"Delete “{self.title.text()}”? This cannot be undone."):
            self.current.path.unlink()
            self.current = None
            self.editor.setEnabled(False)
            self.reload()

    def view(self) -> None:
        if self.current is None:
            return
        self.window.preview()
        server = self.window.preview_server
        if server is None:
            return
        rel = self.current.path.relative_to(self.content_dir)
        data = self.current.data
        if data.get("url"):
            url = str(data["url"])
        elif rel.name == "_index.md":
            url = "/" + "/".join(rel.parent.parts) + "/"
        else:
            url = "/" + "/".join([*rel.parent.parts, str(data.get("slug") or rel.stem)]) + "/"
        QDesktopServices.openUrl(QUrl(server.url.rstrip("/") + url.replace("//", "/")))
