"""Software, products, orders and customers: a list and a form."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Optional

import yaml
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QSpinBox,
                               QSplitter, QVBoxLayout, QWidget)

from ..docfile import DocFile
from ..site.content import urlize
from .widgets import (ChipEditor, Field, Header, ImagePicker, MarkdownEditor, button, card, confirm,
                      hbox, label, scroll, warn)


class ListEditor(QWidget):
    """Base: subclasses supply items(), title_of(), build_form(), load_form(), save_form()."""

    TITLE = ""
    SUBTITLE = ""
    NEW_LABEL = "New"
    EMPTY = "Nothing here yet."

    def __init__(self, ws, window):
        super().__init__()
        self.ws = ws
        self.window = window
        self.current = None
        self.dirty = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.addWidget(Header(self.TITLE, self.SUBTITLE, button(self.NEW_LABEL, "plus", "primary", on_click=self.new)))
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
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)
        self.form = QWidget()
        self.form_layout = QVBoxLayout(self.form)
        self.form_layout.setSpacing(10)
        self.build_form(self.form_layout)
        self.form_layout.addStretch(1)
        rl.addWidget(scroll(self.form), 1)
        self.status = label("", "hint")
        self.save_btn = button("Save", "save", "primary", "Ctrl+S", on_click=self.save)
        self.delete_btn = button("Delete", "trash", "danger", on_click=self.delete)
        rl.addLayout(hbox(self.delete_btn, self.status, None, *self.extra_buttons(), self.save_btn))
        from PySide6.QtWidgets import QStackedWidget
        self.right_stack = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        self.empty_label = label(self.EMPTY, "subtitle", wrap=True)
        self.empty_label.setAlignment(Qt.AlignCenter)
        el.addWidget(self.empty_label)
        self.empty_btn = button(self.NEW_LABEL, "plus", "primary", on_click=self.new)
        el.addWidget(self.empty_btn, 0, Qt.AlignCenter)
        el.addStretch(2)
        self.right_stack.addWidget(empty)
        self.right_stack.addWidget(right)
        split.addWidget(self.right_stack)
        split.setSizes([280, 820])
        outer.addWidget(split, 1)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save)
        self.form.setEnabled(False)
        self.reload()

    # hooks
    def items(self) -> list: return []
    def title_of(self, item) -> str: return str(item)
    def key_of(self, item) -> str: return str(getattr(item, "path", item))
    def build_form(self, lay) -> None: pass
    def load_form(self, item) -> None: pass
    def save_form(self, item) -> None: pass
    def create(self) -> Optional[object]: return None
    def remove(self, item) -> None: Path(item.path).unlink()
    def extra_buttons(self) -> list: return []

    def watch(self, *widgets) -> None:
        for w in widgets:
            for sig in ("textChanged", "toggled", "currentTextChanged", "valueChanged", "changed"):
                s = getattr(w, sig, None)
                if s is not None:
                    try:
                        s.connect(self._mark)
                    except (TypeError, RuntimeError):
                        pass

    def _mark(self, *_):
        if self.current is not None and not getattr(self, "_loading", False):
            self.dirty = True
            self.status.setText("Unsaved changes")

    def reload(self) -> None:
        keep = self.key_of(self.current) if self.current is not None else None
        self.list.blockSignals(True)
        self.list.clear()
        q = self.search.text().lower().strip()
        select = None
        self._items = {}
        for it in self.items():
            text = self.title_of(it)
            if q and q not in text.lower():
                continue
            li = QListWidgetItem(text)
            key = self.key_of(it)
            li.setData(Qt.UserRole, key)
            self._items[key] = it
            self.list.addItem(li)
            if key == keep:
                select = li
        self.list.blockSignals(False)
        has = self.list.count() > 0
        self.right_stack.setCurrentIndex(1 if has else 0)
        self.empty_label.setText(self.EMPTY if not q else "Nothing matches your search.")
        self.empty_btn.setVisible(not q)
        if select:
            self.list.setCurrentItem(select)
        elif self.list.count() and self.current is None:
            self.list.setCurrentRow(0)

    def _picked(self, li, _prev) -> None:
        if li is None:
            return
        if self.dirty and not confirm(self, "Unsaved changes", "Leave without saving your changes?", "Leave"):
            return
        self.current = self._items[li.data(Qt.UserRole)]
        self._loading = True
        try:
            self.load_form(self.current)
        finally:
            self._loading = False
        self.form.setEnabled(True)
        self.dirty = False
        self.status.setText("")

    def save(self) -> None:
        if self.current is None:
            return
        try:
            self.save_form(self.current)
        except Exception as exc:
            warn(self, "Could not save", str(exc))
            return
        self.dirty = False
        self.status.setText("Saved")
        QTimer.singleShot(2500, lambda: self.status.setText("") if not self.dirty else None)
        self.reload()

    def new(self) -> None:
        item = self.create()
        if item is None:
            return
        self.current = item
        self.dirty = False
        self.reload()

    def do(self, action: str) -> None:
        if action == "new":
            self.new()

    def delete(self) -> None:
        if self.current is not None and confirm(self, "Delete", f"Delete “{self.title_of(self.current).splitlines()[0]}”? This cannot be undone."):
            self.remove(self.current)
            self.current = None
            self.form.setEnabled(False)
            self.reload()


def _unique(folder: Path, slug: str) -> Path:
    path = folder / f"{slug}.md"
    n = 2
    while path.exists():
        path = folder / f"{slug}-{n}.md"
        n += 1
    return path


# ---------------------------------------------------------------------------
# Software
# ---------------------------------------------------------------------------

PLATFORMS = ["Linux", "Windows", "macOS", "Android", "Wear OS", "iOS", "Web"]


class SoftwarePanel(ListEditor):
    TITLE = "Software"
    SUBTITLE = "Each title gets its own page on your website, and a card in the catalogue."
    NEW_LABEL = "Add software"
    EMPTY = "No software yet. Add your first title and it gets its own page on your website."

    def items(self):
        root = self.ws.records("software")
        docs = [DocFile.read(p) for p in sorted(root.rglob("*.md"))] if root.is_dir() else []
        return sorted(docs, key=lambda d: str(d.data.get("linkTitle") or d.data.get("title") or "").lower())

    def title_of(self, d):
        name = str(d.data.get("linkTitle") or d.data.get("title") or d.path.stem)
        tags = d.data.get("tags") or []
        extra = " · new release" if "New Releases" in tags else (" · in development" if "In Development" in tags else "")
        return f"{name}{extra}\n{d.data.get('title') or ''}"

    def key_of(self, d):
        return str(d.path)

    def build_form(self, lay):
        static = self.ws.site_dir / "static"
        self.f_title = QLineEdit()
        self.f_short = QLineEdit()
        self.f_tagline = QLineEdit()
        self.f_desc = QLineEdit()
        self.f_category = QComboBox()
        self.f_category.setEditable(True)
        self.f_category.addItems(["Applications", "Games", "Wear OS"])
        self.f_new = QCheckBox("New release (pinned to the top of the home page)")
        self.f_dev = QCheckBox("In development")
        self.f_tags = ChipEditor(placeholder="Add a topic…")
        self.f_platforms = ChipEditor(PLATFORMS, "Other platform…")
        self.f_url = QLineEdit()
        self.f_url.setPlaceholderText("https://… (leave empty if it is not out yet)")
        self.f_url_label = QLineEdit()
        self.f_url_label.setPlaceholderText("Get it")
        self.f_links = QPlainTextEdit()
        self.f_links.setPlaceholderText("Source code | https://github.com/…\nRelease notes | https://…")
        self.f_links.setFixedHeight(80)
        self.f_price = QLineEdit()
        self.f_price.setPlaceholderText("Free")
        self.f_sale = QDoubleSpinBox()
        self.f_sale.setRange(0, 100000)
        self.f_sale.setDecimals(2)
        self.f_sale.setSpecialValueText("Not for sale")
        self.f_version = QLineEdit()
        self.f_license = QLineEdit()
        self.f_requires = QLineEdit()
        self.f_privacy = QLineEdit()
        self.f_privacy.setPlaceholderText("/privacy/<name>/")
        self.f_icon = ImagePicker(static, "software")
        self.f_hero = ImagePicker(static, "software", 120)
        self.f_hero_caption = QLineEdit()
        self.f_body = MarkdownEditor(static, "software")
        self.f_body.setMinimumHeight(320)

        def section(title):
            lay.addWidget(label(title, "section"))

        section("About it")
        lay.addLayout(hbox(Field("Name", self.f_title, "The full name, e.g. ED Live Dashboard"),
                           Field("Short name", self.f_short, "Used on cards, e.g. EDLD")))
        lay.addWidget(Field("Tagline", self.f_tagline, "A few words under the name"))
        lay.addWidget(Field("Description", self.f_desc, "One or two sentences for cards and link previews"))
        lay.addLayout(hbox(Field("Category", self.f_category), None))
        lay.addWidget(self.f_new)
        lay.addWidget(self.f_dev)
        lay.addWidget(Field("Runs on", self.f_platforms))
        lay.addWidget(Field("Topics", self.f_tags))
        section("Getting it")
        lay.addLayout(hbox(Field("Where to get it", self.f_url), Field("Button text", self.f_url_label)))
        lay.addWidget(Field("More links", self.f_links, "One per line: label | address"))
        lay.addLayout(hbox(Field("Price (as shown)", self.f_price), Field("Sale price", self.f_sale, "For titles you sell")))
        section("Details")
        lay.addLayout(hbox(Field("Version", self.f_version), Field("License", self.f_license)))
        lay.addWidget(Field("Requires", self.f_requires))
        lay.addWidget(Field("Privacy policy link", self.f_privacy))
        section("Pictures")
        lay.addLayout(hbox(Field("Icon", self.f_icon), Field("Main screenshot", self.f_hero)))
        lay.addWidget(Field("Screenshot caption", self.f_hero_caption))
        section("Page text")
        lay.addWidget(self.f_body)
        self.watch(self.f_title, self.f_short, self.f_tagline, self.f_desc, self.f_category, self.f_new,
                   self.f_dev, self.f_tags, self.f_platforms, self.f_url, self.f_url_label, self.f_links,
                   self.f_price, self.f_sale, self.f_version, self.f_license, self.f_requires,
                   self.f_privacy, self.f_icon, self.f_hero, self.f_hero_caption, self.f_body)

    def extra_buttons(self):
        return [button("View on site", "external-link", on_click=self.view)]

    def load_form(self, d):
        g = d.get
        self.f_title.setText(str(g("title") or ""))
        self.f_short.setText(str(g("linkTitle") or ""))
        self.f_tagline.setText(str(g("software.tagline") or ""))
        self.f_desc.setText(str(g("description") or ""))
        cats = g("categories") or []
        self.f_category.setCurrentText(str(cats[0]) if cats else "Applications")
        tags = [str(t) for t in g("tags") or []]
        self.f_new.setChecked("New Releases" in tags)
        self.f_dev.setChecked("In Development" in tags)
        self.f_tags.set_values([t for t in tags if t not in ("New Releases", "In Development")])
        self.f_platforms.set_values([str(p) for p in g("platforms") or g("software.platforms") or []])
        self.f_url.setText(str(g("software.url") or ""))
        self.f_url_label.setText(str(g("software.url_label") or ""))
        self.f_links.setPlainText("\n".join(f"{l.get('label', '')} | {l.get('url', '')}" for l in g("software.links") or []))
        self.f_price.setText(str(g("software.price") or ""))
        self.f_sale.setValue(float(g("sale.price") or 0))
        self.f_version.setText(str(g("software.version") or ""))
        self.f_license.setText(str(g("software.license") or ""))
        self.f_requires.setText(str(g("software.requires") or ""))
        self.f_privacy.setText(str(g("software.privacy") or ""))
        self.f_icon.set_value(str(g("software.icon") or ""))
        self.f_hero.set_value(str(g("software.hero.src") or ""))
        self.f_hero_caption.setText(str(g("software.hero.caption") or ""))
        self.f_body.set_text(d.body)

    def save_form(self, d):
        s = d.set
        d.data.setdefault("format", 1)
        d.data.setdefault("kind", "software")
        s("title", self.f_title.text().strip())
        s("linkTitle", self.f_short.text().strip())
        s("description", self.f_desc.text().strip())
        cat = self.f_category.currentText().strip()
        s("categories", [cat] if cat else [])
        tags = (["New Releases"] if self.f_new.isChecked() else []) + (["In Development"] if self.f_dev.isChecked() else [])
        s("tags", self.f_tags.values() + tags if tags else self.f_tags.values())
        s("platforms", self.f_platforms.values())
        if isinstance(d.data.get("software"), dict):
            d.data["software"].pop("platforms", None)
        s("software.tagline", self.f_tagline.text().strip())
        s("software.url", self.f_url.text().strip())
        s("software.url_label", self.f_url_label.text().strip())
        links = []
        for line in self.f_links.toPlainText().splitlines():
            if "|" in line:
                lab, url = line.split("|", 1)
                if lab.strip() and url.strip():
                    links.append({"label": lab.strip(), "url": url.strip()})
        s("software.links", links)
        s("software.price", self.f_price.text().strip())
        if self.f_sale.value() > 0:
            s("sale.price", round(self.f_sale.value(), 2))
        else:
            d.data.pop("sale", None)
        for key, w in (("version", self.f_version), ("license", self.f_license),
                       ("requires", self.f_requires), ("privacy", self.f_privacy)):
            s(f"software.{key}", w.text().strip())
        s("software.icon", self.f_icon.value())
        if self.f_hero.value():
            s("software.hero.src", self.f_hero.value())
            s("software.hero.caption", self.f_hero_caption.text().strip())
        else:
            if isinstance(d.data.get("software"), dict):
                d.data["software"].pop("hero", None)
        d.body = self.f_body.text()
        d.write()

    def create(self):
        root = self.ws.records("software")
        root.mkdir(parents=True, exist_ok=True)
        path = _unique(root, "new-title")
        d = DocFile(path=path, data={"format": 1, "kind": "software", "title": "New title",
                                     "date": dt.date.today(), "categories": ["Applications"],
                                     "tags": ["In Development"], "platforms": [],
                                     "software": {"tagline": ""}}, body="")
        d.write()
        return d

    def view(self):
        if self.current is None:
            return
        self.window.preview()
        srv = self.window.preview_server
        if srv:
            rel = self.current.path.relative_to(self.ws.records("software"))
            QDesktopServices.openUrl(QUrl(srv.url + "software/" + "/".join([*rel.parent.parts, rel.stem]) + "/"))


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

class RecipeDialog(QDialog):
    """Materials and lines, edited as YAML: the full recipe, for when the form is not enough."""

    def __init__(self, parent, data: dict):
        super().__init__(parent)
        self.setWindowTitle("Recipe")
        self.resize(720, 560)
        lay = QVBoxLayout(self)
        lay.addWidget(label("Materials, parts and time. Costs here never appear on the website.", "hint", wrap=True))
        self.text = QPlainTextEdit()
        self.text.setPlainText(yaml.safe_dump({"materials": data.get("materials") or {}, "lines": data.get("lines") or []},
                                              sort_keys=False, allow_unicode=True))
        lay.addWidget(self.text, 1)
        self.result = None
        lay.addLayout(hbox(None, button("Cancel", on_click=self.reject), button("Use this", "check", "primary", on_click=self._ok)))

    def _ok(self):
        try:
            data = yaml.safe_load(self.text.toPlainText()) or {}
            if not isinstance(data, dict):
                raise ValueError("expected materials: and lines:")
        except Exception as exc:
            warn(self, "Not valid", str(exc))
            return
        self.result = data
        self.accept()


class ProductsPanel(ListEditor):
    TITLE = "Products"
    SUBTITLE = "What you make and sell. Products marked “On the website” appear in your catalog."
    NEW_LABEL = "Add a product"
    EMPTY = "No products yet. Add something you make or sell; you choose whether it shows on your website."

    def items(self):
        root = self.ws.records("products")
        docs = []
        for p in sorted(root.rglob("*.md")) if root.is_dir() else []:
            d = DocFile.read(p)
            if d.data.get("kind") in (None, "product"):
                docs.append(d)
        return sorted(docs, key=lambda d: str(d.data.get("title") or "").lower())

    def title_of(self, d):
        from ..plugins.catalog import to_number
        l = d.data.get("listing") or {}
        price = to_number(l.get("price")) or to_number(l.get("price_from"))
        state = "on the website" if l and not d.data.get("draft") else "not listed"
        return f"{d.data.get('title') or d.path.stem}\n{(f'${price:,.2f} · ') if price else ''}{state}"

    def build_form(self, lay):
        static = self.ws.site_dir / "static"
        self.f_title = QLineEdit()
        self.f_blurb = QLineEdit()
        self.f_listed = QCheckBox("On the website")
        self.f_featured = QCheckBox("Featured on the home page")
        self.f_category = QLineEdit()
        self.f_price = QDoubleSpinBox()
        self.f_price.setRange(0, 1_000_000)
        self.f_price.setPrefix("$")
        self.f_price.setSpecialValueText("Price on request")
        self.f_from = QCheckBox("Starting price (“From $…”)")
        self.f_note = QLineEdit()
        self.f_note.setPlaceholderText("e.g. plus delivery")
        self.f_made = QCheckBox("Made to order")
        self.f_stock = QSpinBox()
        self.f_stock.setRange(0, 100000)
        self.f_sold = QCheckBox("Sold out")
        self.f_lead = QLineEdit()
        self.f_lead.setPlaceholderText("e.g. 3–4 weeks")
        self.f_dims = QLineEdit()
        self.f_finish = QLineEdit()
        self.f_weight = QLineEdit()
        self.f_sku = QLineEdit()
        self.f_image = ImagePicker(static, "catalog", 110)
        self.f_more = QPlainTextEdit()
        self.f_more.setPlaceholderText("/images/catalog/other-view.jpg (one per line)")
        self.f_more.setFixedHeight(64)
        self.f_body = MarkdownEditor(static, "catalog")
        self.f_body.setMinimumHeight(240)
        self.recipe_label = label("", "hint", wrap=True)

        lay.addWidget(label("Listing", "section"))
        lay.addWidget(Field("Name", self.f_title))
        lay.addWidget(Field("Short description", self.f_blurb, "Shown on the product card"))
        lay.addLayout(hbox(self.f_listed, self.f_featured, None))
        lay.addLayout(hbox(Field("Category", self.f_category, "Groups the catalog page"), Field("SKU", self.f_sku)))
        lay.addLayout(hbox(Field("Price", self.f_price), Field("Price note", self.f_note)))
        lay.addWidget(self.f_from)
        lay.addLayout(hbox(self.f_made, Field("In stock", self.f_stock), self.f_sold, None))
        lay.addWidget(Field("Lead time", self.f_lead))
        lay.addLayout(hbox(Field("Dimensions", self.f_dims), Field("Finish", self.f_finish), Field("Weight", self.f_weight)))
        lay.addWidget(label("Pictures", "section"))
        lay.addWidget(Field("Main picture", self.f_image))
        lay.addWidget(Field("More pictures", self.f_more))
        lay.addWidget(label("Description", "section"))
        lay.addWidget(self.f_body)
        lay.addWidget(label("Recipe and costs", "section"))
        lay.addWidget(self.recipe_label)
        lay.addLayout(hbox(button("Edit recipe…", "edit", on_click=self.edit_recipe), None))
        self.f_made.toggled.connect(lambda on: self.f_stock.setEnabled(not on))
        self.watch(self.f_title, self.f_blurb, self.f_listed, self.f_featured, self.f_category, self.f_price,
                   self.f_from, self.f_note, self.f_made, self.f_stock, self.f_sold, self.f_lead, self.f_dims,
                   self.f_finish, self.f_weight, self.f_sku, self.f_image, self.f_more, self.f_body)

    def _recipe_text(self, d):
        mats = d.data.get("materials") or {}
        lines = d.data.get("lines") or []
        if not mats and not lines:
            return "No recipe yet. Add materials and time to price orders from this product."
        return f"{len(mats)} material(s), {len(lines)} line(s). Orders made from this product copy the recipe as it is then."

    def load_form(self, d):
        l = d.data.get("listing") or {}
        from ..plugins.catalog import to_number
        self.f_title.setText(str(d.data.get("title") or ""))
        self.f_blurb.setText(str(l.get("blurb") or d.data.get("summary") or ""))
        self.f_listed.setChecked(bool(l) and not d.data.get("draft"))
        self.f_featured.setChecked(bool(l.get("featured")))
        self.f_category.setText(str(l.get("category") or ""))
        price = to_number(l.get("price")) or to_number(l.get("price_from")) or 0
        self.f_price.setValue(price)
        self.f_from.setChecked("price_from" in l and "price" not in l)
        self.f_note.setText(str(l.get("price_note") or ""))
        self.f_made.setChecked(not l.get("stock"))
        self.f_stock.setValue(int(l.get("stock") or 0))
        self.f_stock.setEnabled(not self.f_made.isChecked())
        self.f_sold.setChecked(bool(l.get("sold_out")))
        for key, w in (("lead_time", self.f_lead), ("dimensions", self.f_dims), ("finish", self.f_finish),
                       ("weight", self.f_weight), ("sku", self.f_sku)):
            w.setText(str(l.get(key) or ""))
        imgs = l.get("images") or []
        self.f_image.set_value(imgs[0] if imgs else "")
        self.f_more.setPlainText("\n".join(imgs[1:]))
        self.f_body.set_text(d.body)
        self.recipe_label.setText(self._recipe_text(d))

    def save_form(self, d):
        d.data.setdefault("format", 1)
        d.data["kind"] = "product"
        d.data.setdefault("id", d.path.stem)
        d.data["title"] = self.f_title.text().strip() or d.path.stem
        listing = dict(d.data.get("listing") or {})
        for k in ("price", "price_from"):
            listing.pop(k, None)
        if self.f_price.value() > 0:
            listing["price_from" if self.f_from.isChecked() else "price"] = round(self.f_price.value(), 2)
        vals = {"blurb": self.f_blurb.text().strip(), "category": self.f_category.text().strip(),
                "price_note": self.f_note.text().strip(), "lead_time": self.f_lead.text().strip(),
                "dimensions": self.f_dims.text().strip(), "finish": self.f_finish.text().strip(),
                "weight": self.f_weight.text().strip(), "sku": self.f_sku.text().strip()}
        for k, v in vals.items():
            if v:
                listing[k] = v
            else:
                listing.pop(k, None)
        listing["featured"] = self.f_featured.isChecked() or None
        listing["sold_out"] = self.f_sold.isChecked() or None
        listing["stock"] = None if self.f_made.isChecked() else self.f_stock.value()
        imgs = [self.f_image.value()] if self.f_image.value() else []
        imgs += [l.strip() for l in self.f_more.toPlainText().splitlines() if l.strip()]
        listing["images"] = imgs or None
        listing = {k: v for k, v in listing.items() if v not in (None, "", [])}
        d.data["listing"] = listing or {"blurb": d.data["title"]}
        if self.f_listed.isChecked():
            d.data.pop("draft", None)
        else:
            d.data["draft"] = True
        d.data["updated"] = dt.date.today()
        d.body = self.f_body.text()
        d.write()

    def edit_recipe(self):
        if self.current is None:
            return
        dlg = RecipeDialog(self, self.current.data)
        if dlg.exec() and dlg.result is not None:
            self.current.data["materials"] = dlg.result.get("materials") or {}
            self.current.data["lines"] = dlg.result.get("lines") or []
            self.recipe_label.setText(self._recipe_text(self.current))
            self._mark()

    def create(self):
        root = self.ws.records("products")
        root.mkdir(parents=True, exist_ok=True)
        path = _unique(root, "new-product")
        d = DocFile(path=path, data={"format": 1, "kind": "product", "id": path.stem, "title": "New product",
                                     "draft": True, "listing": {"blurb": ""}, "materials": {}, "lines": []})
        d.write()
        return d


# ---------------------------------------------------------------------------
# Customers and orders
# ---------------------------------------------------------------------------

class CustomersPanel(ListEditor):
    TITLE = "Customers"
    SUBTITLE = "People and companies you sell to."
    NEW_LABEL = "Add a customer"
    EMPTY = "No customers yet. Add the people you sell to, so orders and invoices can name them."

    def items(self):
        from ..plugins.documents import customers
        return sorted(customers(self.ws), key=lambda c: c.name.lower())

    def title_of(self, c):
        return f"{c.name or c.id}\n{c.email}"

    def build_form(self, lay):
        self.f_name, self.f_email, self.f_phone = QLineEdit(), QLineEdit(), QLineEdit()
        self.f_address = QPlainTextEdit()
        self.f_address.setFixedHeight(80)
        self.f_notes = QPlainTextEdit()
        lay.addWidget(Field("Name", self.f_name))
        lay.addLayout(hbox(Field("Email", self.f_email), Field("Phone", self.f_phone)))
        lay.addWidget(Field("Address", self.f_address))
        lay.addWidget(Field("Notes", self.f_notes, "Only you see these"))
        self.watch(self.f_name, self.f_email, self.f_phone, self.f_address, self.f_notes)

    def load_form(self, c):
        self.f_name.setText(c.name)
        self.f_email.setText(c.email)
        self.f_phone.setText(c.phone)
        self.f_address.setPlainText(c.address)
        self.f_notes.setPlainText(c.notes)

    def save_form(self, c):
        c.name = self.f_name.text().strip()
        c.email = self.f_email.text().strip()
        c.phone = self.f_phone.text().strip()
        c.address = self.f_address.toPlainText().strip()
        c.notes = self.f_notes.toPlainText().strip()
        c.save()

    def create(self):
        from ..records.models import Customer
        root = self.ws.records("customers")
        root.mkdir(parents=True, exist_ok=True)
        path = _unique(root, "new-customer")
        c = Customer(id=path.stem, name="New customer")
        c.save(path)
        return c


class OrdersPanel(ListEditor):
    TITLE = "Orders"
    SUBTITLE = "Every sale from first quote to final receipt. Make the PDFs from here."
    NEW_LABEL = "Start an order"
    EMPTY = "No orders yet. An order starts as a quote; make its PDFs from here as it moves along."

    def items(self):
        from ..plugins.documents import orders
        return sorted(orders(self.ws), key=lambda o: (o.opened or dt.date.min), reverse=True)

    def title_of(self, o):
        from ..records.models import STATUS_LABELS
        from ..records.totals import compute
        try:
            total = compute(o).grand_total.format(self.ws.profile.currency_symbol)
        except Exception:
            total = ""
        return f"{o.title or o.id}\n{STATUS_LABELS.get(o.status, o.status)} · {o.customer.name or 'no customer'} · {total}"

    def build_form(self, lay):
        from ..records.models import STATUSES, STATUS_LABELS
        self.f_title = QLineEdit()
        self.f_status = QComboBox()
        for s in STATUSES:
            self.f_status.addItem(STATUS_LABELS[s], s)
        self.f_note = QLineEdit()
        self.f_note.setPlaceholderText("A note for the history, e.g. deposit received")
        self.summary = label("", "hint", wrap=True)
        self.f_doc = QComboBox()
        for key, lab in (("quote", "Quote"), ("invoice", "Invoice"), ("receipt", "Receipt"), ("worksheet", "Worksheet (just for you)")):
            self.f_doc.addItem(lab, key)
        lay.addWidget(Field("Title", self.f_title))
        lay.addLayout(hbox(Field("Status", self.f_status), Field("Note", self.f_note)))
        lay.addWidget(label("Totals", "section"))
        lay.addWidget(self.summary)
        lay.addWidget(label("Documents", "section"))
        lay.addLayout(hbox(self.f_doc, button("Make PDF", "printer", "primary", on_click=self.make_pdf),
                           button("Show folder", "folder-open", on_click=self.show_folder), None))
        self.watch(self.f_title, self.f_status, self.f_note)

    def load_form(self, o):
        from ..records.totals import compute
        self.f_title.setText(o.title)
        self.f_status.setCurrentIndex(max(0, self.f_status.findData(o.status)))
        self.f_note.clear()
        cur = self.ws.profile.currency_symbol
        try:
            t = compute(o)
            self.summary.setText(f"Customer: {o.customer.name or '—'}\nTotal {t.grand_total.format(cur)} · "
                                 f"paid {t.paid.format(cur)} · balance {t.balance.format(cur)}\n"
                                 f"Margin {t.margin.format(cur)} ({t.margin_percent:.0f}%)")
        except Exception as exc:
            self.summary.setText(f"Could not total this order: {exc}")

    def save_form(self, o):
        o.title = self.f_title.text().strip() or o.title
        status = self.f_status.currentData()
        if status != o.status or self.f_note.text().strip():
            o.set_status(status, self.f_note.text().strip())
        o.save()

    def make_pdf(self):
        if self.current is None:
            return
        from ..plugins.documents import render
        try:
            path = render(self.ws, self.current, self.f_doc.currentData())
        except Exception as exc:
            warn(self, "Could not make the PDF", str(exc))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def show_folder(self):
        self.ws.documents_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.ws.documents_dir)))

    def create(self):
        from ..plugins.catalog import products
        from ..plugins.documents import customers
        from ..records.models import Customer, Order, slugify
        dlg = QDialog(self)
        dlg.setWindowTitle("Start an order")
        lay = QVBoxLayout(dlg)
        prod = QComboBox()
        prod.addItem("Nothing yet — a blank order", None)
        for p in products(self.ws):
            prod.addItem(p.title, p)
        cust = QComboBox()
        cust.addItem("No customer yet", None)
        for c in customers(self.ws):
            cust.addItem(c.name, c)
        title = QLineEdit()
        lay.addWidget(Field("From product", prod, "Copies its recipe and price into the order"))
        lay.addWidget(Field("Customer", cust))
        lay.addWidget(Field("Title", title))
        lay.addLayout(hbox(None, button("Cancel", on_click=dlg.reject), button("Start", "check", "primary", on_click=dlg.accept)))
        if not dlg.exec():
            return None
        today = dt.date.today()
        oid = f"{today.year}-{today:%m%d}"
        root = self.ws.records("orders")
        root.mkdir(parents=True, exist_ok=True)
        path = _unique(root, slugify(oid))
        oid = path.stem
        customer = cust.currentData() or Customer()
        if prod.currentData() is not None:
            order = Order.from_product(prod.currentData(), oid, customer, title=title.text().strip())
        else:
            order = Order(id=oid, title=title.text().strip() or oid, status="quote", opened=today, customer=customer)
        if self.ws.profile.tax_rate is not None:
            order.tax_rate = self.ws.profile.tax_rate
            order.tax_jurisdiction = self.ws.profile.tax_jurisdiction
        order.save(path)
        return order
