"""Orders and customers: a list and a form. ListEditor is shared with the catalog."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Optional

import yaml
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QDialog, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QSplitter, QVBoxLayout, QWidget)

from .widgets import Field, Header, button, confirm, hbox, label, scroll, warn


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
        self.build_left(ll)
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
    def build_left(self, lay) -> None: pass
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
# Recipes (catalog items of the made-to-order kind)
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
