"""Orders and customers."""

from __future__ import annotations

import dataclasses
import datetime as dt
from decimal import Decimal, InvalidOperation
from typing import Optional

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QDialog, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout

from indevlin.appkit.gui.records import ListEditor, unique
from indevlin.appkit.gui.tree import Row
from .widgets import Field, LongText, button, hbox, label, warn

from ..plugins.documents import customers, orders, render
from ..recipes import products, start_order
from ..records.models import STATUS_LABELS, STATUSES, Customer, Line, Order, Payment
from ..records.totals import compute

#: What each state is followed by, and what doing it is called.
NEXT = {'quote': ('accepted', 'They accepted it'), 'accepted': ('building', 'Start the work'), 'building': ('completed', 'It is finished')}
#: The state's name over the orders in it.
GROUPS = {'quote': 'Quotes', 'accepted': 'Accepted', 'building': 'In progress', 'completed': 'Completed', 'canceled': 'Canceled'}
#: The document an order in each state usually needs.
DOCUMENT = {'quote': 'quote', 'accepted': 'invoice', 'building': 'invoice', 'completed': 'receipt', 'canceled': 'invoice'}


def number(text: str, what: str) -> Decimal:
    text = text.replace('$', '').replace(',', '').strip()
    try:
        return Decimal(text or '0')
    except InvalidOperation:
        raise ValueError(f'{what}: {text!r} is not a number') from None


def day(text: str, what: str) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat(text.strip()) if text.strip() else None
    except ValueError:
        raise ValueError(f'{what}: write the date as 2027-01-31') from None


def tidy(value) -> str:
    return '' if value is None else f'{value.normalize():f}' if isinstance(value, Decimal) else str(value)


def table(*headings: str) -> QTableWidget:
    t = QTableWidget(0, len(headings))
    t.setHorizontalHeaderLabels(headings)
    head = t.horizontalHeader()
    head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    head.setSectionResizeMode(QHeaderView.ResizeToContents)
    t.verticalHeader().setVisible(False)
    t.setSelectionBehavior(QTableWidget.SelectRows)
    t.setFixedHeight(142)
    return t


class CustomersPanel(ListEditor):
    TITLE = 'Customers'
    SUBTITLE = 'People and companies you sell to.'
    NEW_LABEL = 'Add a customer'
    EMPTY = 'No customers yet. Add the people you sell to, so orders and invoices can name them.'

    def items(self):
        return sorted(customers(self.ws), key=lambda c: c.name.lower())

    def rows(self):
        made_for = {}
        for o in orders(self.ws):
            made_for[o.customer.id or o.customer.name] = made_for.get(o.customer.id or o.customer.name, 0) + 1
        return [Row(self.key_of(c), c.name or c.id, c.email, str(made_for.get(c.id) or made_for.get(c.name) or ''), 'users', item=c) for c in self.items()]

    def title_of(self, c):
        return f'{c.name or c.id}\n{c.email}'

    def menu_for(self, key):
        more = [('Start an order for them', 'receipt', lambda: self.window.go('orders', f'new:{self.current.id}')), None, ('Delete', 'trash', self.delete)] if key else []
        return [(self.NEW_LABEL + '…', 'plus', self.new), *more]

    def searched(self, c):
        return f'{c.name} {c.email} {c.phone} {c.address} {c.notes}'

    def build_form(self, lay):
        self.f_name, self.f_email, self.f_phone = QLineEdit(), QLineEdit(), QLineEdit()
        self.f_address, self.f_notes = LongText(80), LongText(110)
        lay.addWidget(Field('Name', self.f_name))
        lay.addLayout(hbox(Field('Email', self.f_email), Field('Phone', self.f_phone)))
        lay.addWidget(Field('Address', self.f_address))
        lay.addWidget(Field('Notes', self.f_notes, 'Only you see these'))
        lay.addWidget(label('Their orders', 'section'))
        self.theirs = QVBoxLayout()
        lay.addLayout(self.theirs)
        lay.addStretch(1)
        self.watch(self.f_name, self.f_email, self.f_phone, self.f_address, self.f_notes)

    def load_form(self, c):
        from .widgets import empty

        for w, value in ((self.f_name, c.name), (self.f_email, c.email), (self.f_phone, c.phone), (self.f_address, c.address), (self.f_notes, c.notes)):
            w.setText(value)
        empty(self.theirs)
        found = [o for o in orders(self.ws) if o.customer.id == c.id or (not o.customer.id and o.customer.name == c.name)]
        for o in sorted(found, key=lambda o: o.opened or dt.date.min, reverse=True):
            text = f'{o.id}   {o.title}   {STATUS_LABELS[o.status]}'
            self.theirs.addWidget(button(text, 'receipt', 'link', on_click=lambda _=False, p=o.path: self.window.go('orders', f'open:{p}')), 0, Qt.AlignLeft)
        if not found:
            self.theirs.addWidget(label('None yet.', 'hint'))

    def extra_buttons(self):
        return [button('Start an order', 'receipt', on_click=lambda: self.window.go('orders', f'new:{self.current.id}') if self.current else None)]

    def save_form(self, c):
        c.name = self.f_name.text().strip()
        c.email = self.f_email.text().strip()
        c.phone = self.f_phone.text().strip()
        c.address = self.f_address.text().strip()
        c.notes = self.f_notes.text().strip()
        c.save()

    def create(self):
        root = self.ws.records('customers')
        root.mkdir(parents=True, exist_ok=True)
        path = unique(root, 'new-customer')
        c = Customer(id=path.stem, name='New customer')
        c.save(path)
        return c


class OrdersPanel(ListEditor):
    TITLE = 'Orders'
    SUBTITLE = 'Each sale, from first quote to final receipt. Drag one to move it on.'
    NEW_LABEL = 'Start an order'
    EMPTY = 'No orders yet. An order starts as a quote, and its documents are made from here as it moves along.'

    def items(self):
        return sorted(orders(self.ws), key=lambda o: (o.opened or dt.date.min, o.id), reverse=True)

    def rows(self):
        """Orders under their states; the ones that are over, by year."""
        found, out = self.items(), []

        def add(o, parent: str) -> None:
            title, _, about = self.title_of(o).partition('\n')
            out.append(Row(self.key_of(o), title, about, self.due(o), 'receipt', parent, o, dim=o.status == 'canceled', moves=True))

        for status in STATUSES if found else ():
            these = [o for o in found if o.status == status]
            over = status in ('completed', 'canceled')
            out.append(Row(status, GROUPS[status], note=str(len(these) or ''), glyph='folder', folder=True, open=bool(these) and not over, dim=not these))
            years = sorted({o.opened.year if o.opened else 0 for o in these}, reverse=True)
            for year in years:
                parent = status
                if over and len(years) > 1:
                    parent = f'{status}/{year}'
                    count = sum((o.opened.year if o.opened else 0) == year for o in these)
                    out.append(Row(parent, str(year or 'No date'), note=str(count), glyph='folder', parent=status, folder=True))
                for o in these:
                    if (o.opened.year if o.opened else 0) == year:
                        add(o, parent)
        return out

    @staticmethod
    def due(o) -> str:
        if not o.due or o.status in ('completed', 'canceled'):
            return ''
        return f'late since {o.due:%d %b}' if o.due < dt.date.today() else f'due {o.due:%d %b}'

    def state_at(self, key: str) -> str:
        """The state a row stands for: a state's own row, a year's, or an order's."""
        return self._items[key].status if key in self._items else key.partition('/')[0]

    def can_drop(self, what: str, where: str) -> bool:
        return what in self._items and bool(where) and self.state_at(where) != self._items[what].status

    def drop(self, what: str, where: str) -> None:
        self.change_state(what, self.state_at(where))

    def change_state(self, key: str, status: str) -> None:
        if self.current is None or self.key_of(self.current) != key:
            self.show_item(self._items[key])
        self.f_status.setCurrentIndex(self.f_status.findData(status))
        self.save()

    def menu_for(self, key: str) -> list:
        if key not in self._items:
            return [(self.NEW_LABEL + '…', 'plus', self.new)]
        now = self._items[key].status
        moves = [(f'Move to {GROUPS[s]}', 'folder', lambda s=s: self.change_state(key, s)) for s in STATUSES if s != now]
        return [(self.NEW_LABEL + '…', 'plus', self.new), None, *moves, None, ('Make the PDF', 'printer', self.make_pdf), None, ('Delete', 'trash', self.delete)]

    def money(self, value) -> str:
        return value.format(self.ws.profile.currency_symbol)

    def title_of(self, o):
        try:
            total = self.money(compute(o).grand_total)
        except Exception:
            total = 'does not add up'
        return f'{o.title or o.id}\n{o.customer.name or "No customer"} · {total}'

    def searched(self, o):
        return f'{self.title_of(o)} {o.id} {o.customer.email} {STATUS_LABELS.get(o.status, o.status)}'

    def build_form(self, lay):
        self.f_title, self.f_due = QLineEdit(), QLineEdit()
        self.f_due.setPlaceholderText('2027-01-31')
        self.f_customer = QComboBox()
        self.state = label('', 'section')
        self.next_btn = button('', 'arrow-right', 'primary', on_click=self.move_on)
        self.f_status = QComboBox()
        for s in STATUSES:
            self.f_status.addItem(STATUS_LABELS[s], s)
        self.f_note = QLineEdit()
        self.f_note.setPlaceholderText('For the history, e.g. deposit received')
        lay.addLayout(hbox(self.state, None, self.next_btn))
        lay.addLayout(hbox(Field('Title', self.f_title), Field('Customer', self.f_customer), Field('Due', self.f_due)))

        lay.addWidget(label('What is being sold', 'section'))
        self.lines = table('Item', 'How many', 'Price each', 'Comes to')
        self.lines.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.lines.itemChanged.connect(self._cell)
        lay.addWidget(self.lines)
        lay.addLayout(
            hbox(
                button('Add a line', 'plus', on_click=lambda: self._add_line(Line(name='Item'))),
                button('Add from the catalog…', 'store', on_click=self.add_product),
                button('', 'trash', 'tool', 'Take the line out', on_click=self.drop_line),
                None,
                button('Materials and time…', 'sliders', on_click=self.costs),
            )
        )
        lay.addWidget(label('A line with no price each is priced from its materials and time.', 'hint'))
        self.f_shipping, self.f_discount, self.f_percent, self.f_tax = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        lay.addLayout(hbox(Field('Delivery', self.f_shipping), Field('Discount', self.f_discount), Field('Discount %', self.f_percent), Field('Sales tax %', self.f_tax)))

        lay.addWidget(label('Payments', 'section'))
        self.pays = table('Date', 'Amount', 'How', 'Reference')
        self.pays.setFixedHeight(112)
        self.pays.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.pays.itemChanged.connect(self._cell)
        lay.addWidget(self.pays)
        lay.addLayout(hbox(button('Record a payment', 'plus', on_click=self.add_payment), button('', 'trash', 'tool', 'Take it out', on_click=self.drop_payment), None))
        self.summary = label('', wrap=True)
        lay.addWidget(self.summary)

        lay.addWidget(label('Documents', 'section'))
        self.f_doc = QComboBox()
        for key, text in (('quote', 'Quote'), ('invoice', 'Invoice'), ('receipt', 'Receipt'), ('worksheet', 'Worksheet (just for you)')):
            self.f_doc.addItem(text, key)
        lay.addLayout(hbox(self.f_doc, button('Make the PDF', 'printer', 'primary', on_click=self.make_pdf), button('Show the folder', 'folder-open', on_click=self.show_folder), None))

        lay.addWidget(label('History', 'section'))
        lay.addLayout(hbox(Field('Change its state to', self.f_status), Field('Note', self.f_note)))
        self.past = label('', 'hint', wrap=True)
        lay.addWidget(self.past)
        lay.addStretch(1)
        self.watch(self.f_title, self.f_customer, self.f_due, self.f_status, self.f_note, self.f_shipping, self.f_discount, self.f_percent, self.f_tax)
        for w in (self.f_shipping, self.f_discount, self.f_percent, self.f_tax):
            w.textChanged.connect(lambda _: self.add_up())

    # ── showing ──────────────────────────────────────────────────────────────────────────

    def load_form(self, o: Order):
        self.f_title.setText(o.title)
        self.f_due.setText(o.due.isoformat() if o.due else '')
        self.f_customer.clear()
        self.f_customer.addItem('No customer yet', None)
        for c in sorted(customers(self.ws), key=lambda c: c.name.lower()):
            self.f_customer.addItem(c.name or c.id, c)
        found = next((i for i in range(1, self.f_customer.count()) if self.f_customer.itemData(i).id == o.customer.id), 0) if o.customer.id else 0
        if not found and o.customer.name:
            self.f_customer.addItem(o.customer.name, o.customer)
            found = self.f_customer.count() - 1
        self.f_customer.setCurrentIndex(found)
        self.f_status.setCurrentIndex(max(0, self.f_status.findData(o.status)))
        self.f_note.clear()
        self.state.setText(f'{o.id}   {STATUS_LABELS[o.status]}')
        step = NEXT.get(o.status)
        self.next_btn.setVisible(bool(step))
        self.next_btn.setText(step[1] if step else '')
        self.f_doc.setCurrentIndex(self.f_doc.findData(DOCUMENT[o.status]))
        self.f_shipping.setText(tidy(o.shipping) if o.shipping else '')
        self.f_discount.setText(tidy(o.discount_amount) if o.discount_amount else '')
        self.f_percent.setText(tidy(o.discount_percent) if o.discount_percent else '')
        self.f_tax.setText(tidy(o.tax_rate * 100) if o.tax_rate is not None else '')
        self.sold: list[Line] = list(o.lines)
        self.materials = dict(o.materials)
        self._fill_lines()
        self.pays.blockSignals(True)
        self.pays.setRowCount(0)
        for p in o.payments:
            self._pay_row(p.date.isoformat() if p.date else '', tidy(p.amount), p.method, p.reference)
        self.pays.blockSignals(False)
        lines = []
        for h in reversed(o.history):
            moved = '' if h.get('from') == h.get('to') else f'{STATUS_LABELS.get(h.get("from"), "")} to {STATUS_LABELS.get(h.get("to"), "")}'
            lines.append('   '.join(x for x in (str(h.get('at', ''))[:16].replace('T', ' '), moved, str(h.get('note', ''))) if x))
        self.past.setText('\n'.join([*lines, f'{o.opened}   Started']))
        self.add_up()

    def _fill_lines(self) -> None:
        self.lines.blockSignals(True)
        self.lines.setRowCount(0)
        for line in self.sold:
            r = self.lines.rowCount()
            self.lines.insertRow(r)
            for c, text in enumerate((line.name, tidy(line.qty), tidy(line.price), '')):
                cell = QTableWidgetItem(text)
                if c == 3:
                    cell.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.lines.setItem(r, c, cell)
        self.lines.blockSignals(False)

    def _pay_row(self, *cells: str) -> None:
        r = self.pays.rowCount()
        self.pays.insertRow(r)
        for c, text in enumerate(cells):
            self.pays.setItem(r, c, QTableWidgetItem(text))

    def _cell(self, _item) -> None:
        self._mark()
        self.add_up()

    def add_up(self) -> None:
        """The totals of what is typed, saved or not."""
        if self.current is None:
            return
        try:
            o = self.typed()
            t = compute(o)
        except Exception as exc:
            self.summary.setText(str(exc).splitlines()[0])
            return
        self.lines.blockSignals(True)
        for r, line in enumerate(t.lines):
            if self.lines.item(r, 3):
                self.lines.item(r, 3).setText(self.money(line.charge))
        self.lines.blockSignals(False)
        self.summary.setText(
            f'<b>Total {self.money(t.grand_total)}</b> &nbsp; paid {self.money(t.paid)} &nbsp; <b>balance {self.money(t.balance)}</b>'
            + (f'<br>Margin {self.money(t.margin)}, {t.margin_percent:.0f}%. Only you see this.' if t.materials_cost.amount else '')
        )

    # ── reading the form ─────────────────────────────────────────────────────────────────

    def typed(self) -> Order:
        """A copy of the order with what is in the form."""
        import copy

        o = copy.copy(self.current)
        o.title = self.f_title.text().strip() or o.title
        o.due = day(self.f_due.text(), 'Due')
        chosen = self.f_customer.currentData()
        if chosen is None:
            o.customer = Customer()
        elif chosen.id != o.customer.id or (self._changed_customer(chosen)):
            o.customer = Customer.from_dict(chosen.snapshot())
        o.lines = []
        for r, line in enumerate(self.sold):
            line = copy.copy(line)
            name, qty, price = (self.lines.item(r, c).text().strip() for c in range(3))
            line.name = name or 'Item'
            line.qty = number(qty or '1', f'{line.name}, how many')
            line.price = number(price, f'{line.name}, price each') if price else None
            o.lines.append(line)
        o.materials = self.materials
        o.shipping = number(self.f_shipping.text(), 'Delivery')
        o.discount_amount, o.discount_percent = number(self.f_discount.text(), 'Discount'), number(self.f_percent.text(), 'Discount %')
        o.tax_rate = number(self.f_tax.text(), 'Sales tax %') / 100 if self.f_tax.text().strip() else None
        o.payments = []
        for r in range(self.pays.rowCount()):
            when, amount, method, ref = ((self.pays.item(r, c).text().strip() if self.pays.item(r, c) else '') for c in range(4))
            note = self.current.payments[r].note if r < len(self.current.payments) else ''
            if amount:
                o.payments.append(Payment(day(when, 'Payment date'), number(amount, 'Payment'), method, ref, note))
        return o

    def _changed_customer(self, chosen: Customer) -> bool:
        """An order still being quoted follows its customer's details; after that they are as they were agreed."""
        return self.current.status == 'quote' and chosen is not self.current.customer and chosen.snapshot() != self.current.customer.snapshot()

    def save_form(self, o: Order):
        new = self.typed()
        compute(new)
        status, note = self.f_status.currentData(), self.f_note.text().strip()
        new.history = list(o.history)
        if status != new.status:
            new.set_status(status, note)
        elif note:
            new.history.append({'at': dt.datetime.now().isoformat(timespec='seconds'), 'from': status, 'to': status, 'note': note})
        new.save()
        self.current = new

    def save(self) -> bool:
        done = super().save()
        if done and self.current is not None:
            self.show_item(self.current)
        return done

    # ── doing things ─────────────────────────────────────────────────────────────────────

    def _add_line(self, line: Line) -> None:
        self._keep_cells()
        self.sold.append(line)
        self._fill_lines()
        self.lines.setCurrentCell(len(self.sold) - 1, 0)
        self._cell(None)

    def _keep_cells(self) -> None:
        for r, line in enumerate(self.sold):
            line.name = self.lines.item(r, 0).text().strip() or line.name
            for c, key in ((1, 'qty'), (2, 'price')):
                text = self.lines.item(r, c).text().strip()
                try:
                    setattr(line, key, number(text, '') if text else (Decimal(1) if key == 'qty' else None))
                except ValueError:
                    pass

    def add_product(self) -> None:
        import copy

        found = products(self.ws)
        if not found:
            warn(self, 'Nothing to add', 'There is nothing in the catalog that can be ordered.')
            return
        pick = QComboBox()
        for p in found:
            pick.addItem(p.title, p)
        dlg = QDialog(self)
        dlg.setWindowTitle('Add from the catalog')
        dlg.setMinimumWidth(420)
        lay = QVBoxLayout(dlg)
        lay.addWidget(Field('Item', pick, 'Its recipe is copied into the order as it is now'))
        lay.addLayout(hbox(None, button('Cancel', on_click=dlg.reject), button('Add', 'check', 'primary', on_click=dlg.accept)))
        if not dlg.exec():
            return
        o = Order.from_product(pick.currentData(), 'x')
        if not o.lines:
            from indevlin.conduits.proprietor.catalog import to_number

            price = to_number(pick.currentData().listing.get('price'))
            o.lines = [Line(name=pick.currentData().title, price=Decimal(str(price)) if price else None)]
        clash = [n for n, m in o.materials.items() if n in self.materials and self.materials[n] != m]
        for name in clash:
            # two recipes that price a material differently keep their own prices
            fresh = f'{name}-{pick.currentData().id}'
            o.materials[fresh] = o.materials.pop(name)
            for line in o.lines:
                line.costs = [dataclasses.replace(c, material=fresh) if c.material == name else c for c in line.costs]
        self._keep_cells()
        self.materials.update(copy.deepcopy(o.materials))
        self.sold += o.lines
        self._fill_lines()
        self._cell(None)

    def drop_line(self) -> None:
        r = self.lines.currentRow()
        if 0 <= r < len(self.sold):
            self._keep_cells()
            del self.sold[r]
            self._fill_lines()
            self._cell(None)

    def costs(self) -> None:
        from .recipe import CostsDialog, costed

        if self.current is None:
            return
        self._keep_cells()
        probe = Order(materials=self.materials, lines=self.sold).to_dict()
        from ..records.models import _yaml_safe

        dlg = CostsDialog(self, _yaml_safe({k: probe.get(k) for k in ('materials', 'lines')}), 'Materials and time')
        if dlg.exec() and dlg.result is not None:
            o = costed(dlg.result)
            self.sold, self.materials = o.lines, o.materials
            self._fill_lines()
            self._cell(None)

    def add_payment(self) -> None:
        if self.current is None:
            return
        try:
            due = tidy(compute(self.typed()).balance.quantize())
        except Exception:
            due = ''
        self.pays.blockSignals(True)
        self._pay_row(dt.date.today().isoformat(), due, self.ws.profile.payment_provider, '')
        self.pays.blockSignals(False)
        self.pays.setCurrentCell(self.pays.rowCount() - 1, 1)
        self._cell(None)

    def drop_payment(self) -> None:
        r = self.pays.currentRow()
        if r >= 0:
            self.pays.removeRow(r)
            self._cell(None)

    def move_on(self) -> None:
        step = NEXT.get(self.current.status) if self.current else None
        if step:
            self.f_status.setCurrentIndex(self.f_status.findData(step[0]))
            self.save()

    def make_pdf(self) -> None:
        if self.current is None or (self.dirty and not self.save()):
            return
        kind = self.f_doc.currentData()
        ws, order = self.ws, self.current
        from indevlin.appkit.gui import threads

        self.status.setText('Making the PDF…')

        def done(result) -> None:
            self.status.setText('')
            if isinstance(result, BaseException):
                warn(self, 'Could not make the PDF', str(result))
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(result)))

        threads.start(self, lambda _job: render(ws, order, kind), on_done=done)

    def show_folder(self) -> None:
        self.ws.documents_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.ws.documents_dir)))

    def do(self, action: str) -> None:
        if action.startswith('new:'):
            self.wanted = action[4:]
            self.new()
        else:
            super().do(action)

    def create(self):
        wanted, self.wanted = getattr(self, 'wanted', ''), ''
        dlg = QDialog(self)
        dlg.setWindowTitle('Start an order')
        dlg.setMinimumWidth(460)
        lay = QVBoxLayout(dlg)
        cust, prod, title = QComboBox(), QComboBox(), QLineEdit()
        cust.addItem('No customer yet', None)
        for c in sorted(customers(self.ws), key=lambda c: c.name.lower()):
            cust.addItem(c.name or c.id, c)
            if c.id == wanted:
                cust.setCurrentIndex(cust.count() - 1)
        prod.addItem('Nothing yet: a blank order', None)
        for p in products(self.ws):
            prod.addItem(p.title, p)
        title.setPlaceholderText('from the product')
        lay.addWidget(Field('Customer', cust))
        lay.addWidget(Field('Product', prod, 'Its recipe or price is copied into the order'))
        lay.addWidget(Field('Title', title))
        lay.addLayout(hbox(None, button('Cancel', on_click=dlg.reject), button('Start', 'check', 'primary', on_click=dlg.accept)))
        if not dlg.exec():
            return None
        return start_order(self.ws, prod.currentData(), cust.currentData(), title.text().strip())


__all__ = ['CustomersPanel', 'OrdersPanel']
