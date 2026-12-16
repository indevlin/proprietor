"""The full-screen interface: orders, customers and the catalog. The website has Pressroom's own."""

from __future__ import annotations

import datetime as dt
import os
import shlex
import subprocess
import webbrowser
from decimal import Decimal
from pathlib import Path
from typing import Callable, Optional

from rich.markup import escape
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Header, RichLog, Static, TabbedContent, TabPane

from pressroom.admin.ops import Ops
from pressroom.admin.tui import AdminApp, Ask, HelpScreen, Pick
from pressroom.plugins.catalog.model import Categories, items

from .help import books
from .identity import NAME
from .plugins.documents import customers, orders, render
from .recipes import products, start_order
from .records.models import STATUS_LABELS, STATUSES, Customer, Payment, RecordError, slugify
from .records.money import to_decimal
from .records.totals import compute
from .settings import Settings
from .workspace import Workspace, WorkspaceError

ERRORS = (RecordError, WorkspaceError, OSError, ValueError)


class SiteApp(AdminApp):
    """Pressroom's interface on this business. Quitting comes back here."""

    def __init__(self, ws: Workspace):
        ops = Ops(ws.display(), ws)
        ops.hosted = True
        super().__init__(ops)

    def books(self) -> list:
        return list(reversed(books()))


class ProprietorApp(App):
    TITLE = NAME
    CSS = """
    #about { padding: 0 1 1 1; height: auto; }
    #detail { height: auto; max-height: 14; padding: 1 1 0 1; border-top: solid $accent 40%; }
    #dialog { width: 84; height: auto; max-height: 80%; padding: 1 2; border: thick $accent; background: $surface; }
    Ask, Pick { align: center middle; }
    Pick OptionList { max-height: 24; }
    .hint { color: $text-muted; }
    HelpScreen #contents { width: 38; border-right: solid $accent 40%; }
    """
    BINDINGS = [
        Binding('n', 'new', 'New'),
        Binding('e', 'edit', 'Edit'),
        Binding('s', 'state', 'State'),
        Binding('p', 'payment', 'Payment'),
        Binding('d', 'document', 'PDF'),
        Binding('a', 'all', 'Open/all'),
        Binding('w', 'website', 'Website'),
        Binding('c', 'check', 'Check'),
        Binding('o', 'open', 'Businesses'),
        Binding('r', 'refresh', 'Refresh'),
        Binding('question_mark,f1', 'help', 'Help', key_display='?'),
        Binding('q', 'quit', 'Quit'),
    ]

    def __init__(self, ws: Workspace):
        super().__init__()
        self.ws = ws
        self.every = False
        self.rows: dict[str, list] = {'orders': [], 'customers': [], 'catalog': []}

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static('', id='about')
        with TabbedContent(id='tabs'):
            for key, title in (('orders', 'Orders'), ('customers', 'Customers'), ('catalog', 'Catalog')):
                with TabPane(title, id=f'tab-{key}'):
                    yield DataTable(id=key, cursor_type='row', zebra_stripes=True)
            with TabPane('Output', id='tab-output'):
                yield RichLog(id='log', wrap=True, markup=False, highlight=False)
        yield Static('', id='detail')
        yield Footer()

    def on_mount(self) -> None:
        self.query_one('#orders', DataTable).add_columns('no.', 'state', 'customer', 'title', 'total', 'to pay', 'due')
        self.query_one('#customers', DataTable).add_columns('name', 'email', 'phone', 'orders')
        self.query_one('#catalog', DataTable).add_columns('category', 'name', 'price', '')
        self.start()

    def start(self) -> None:
        tabs = self.query_one('#tabs', TabbedContent)
        for key, feature in (('orders', 'documents'), ('customers', 'documents'), ('catalog', 'catalog')):
            (tabs.show_tab if self.ws.enabled(feature) else tabs.hide_tab)(f'tab-{key}')
        tabs.active = 'tab-orders' if self.ws.enabled('documents') else 'tab-catalog' if self.ws.enabled('catalog') else 'tab-output'
        self.fill()
        self.call_after_refresh(self.focus_table)

    def focus_table(self) -> None:
        if self.where in self.rows:
            self.query_one(f'#{self.where}').focus()

    @property
    def where(self) -> str:
        return (self.query_one('#tabs', TabbedContent).active or '').removeprefix('tab-')

    def money(self, value) -> str:
        return value.format(self.ws.profile.currency_symbol)

    def fill(self) -> None:
        ws = self.ws
        every = sorted(orders(ws), key=lambda o: (o.opened or dt.date.min, o.id), reverse=True)
        self.rows['orders'] = [o for o in every if self.every or o.status not in ('completed', 'canceled')]
        self.rows['customers'] = sorted(customers(ws), key=lambda c: c.name.lower())
        cats = Categories.load(ws)
        self.rows['catalog'] = sorted(items(ws), key=lambda i: (i.category, i.title.lower()))
        owed, table = Decimal(0), self.query_one('#orders', DataTable)
        self.clear(table)
        for o in self.rows['orders']:
            try:
                t = compute(o)
                total, left = self.money(t.grand_total), self.money(t.balance)
                owed += t.balance.amount if o.status in ('accepted', 'building') else 0
            except Exception:
                total, left = 'does not add up', ''
            due = f'[red]{o.due}[/]' if o.due and o.due < dt.date.today() and o.status not in ('completed', 'canceled') else str(o.due or '')
            table.add_row(o.id, STATUS_LABELS[o.status], escape(o.customer.name), escape(o.title), total, left, due)
        table = self.query_one('#customers', DataTable)
        self.clear(table)
        for c in self.rows['customers']:
            table.add_row(escape(c.name or c.id), escape(c.email), escape(c.phone), str(sum(o.customer.id == c.id for o in every)))
        table = self.query_one('#catalog', DataTable)
        self.clear(table)
        for i in self.rows['catalog']:
            listing = i.data.get('listing') or {}
            price = listing.get('price') or listing.get('price_from') or ''
            table.add_row(escape(i.category or 'none'), escape(i.title), str(price), 'not on the website' if i.draft and ws.has_site else i.kind(cats))
        parts = [f'{sum(o.status == s for o in every)} {STATUS_LABELS[s].lower()}' for s in STATUSES if any(o.status == s for o in every)]
        text = f'[b]{escape(ws.display())}[/b]   {escape(str(ws.root))}'
        if ws.enabled('documents'):
            text += f'\n{", ".join(parts) or "no orders"}' + (f'   {ws.profile.currency_symbol}{owed:,.2f} to come' if owed else '')
        self.query_one('#about', Static).update(text)
        self.show_detail()

    @staticmethod
    def clear(table: DataTable) -> None:
        at = table.cursor_row
        table.clear()
        table.call_after_refresh(lambda: table.move_cursor(row=min(max(at, 0), max(0, table.row_count - 1))))

    def selected(self, key: str = ''):
        key = key or self.where
        if key not in self.rows:
            return None
        row = self.query_one(f'#{key}', DataTable).cursor_row
        return self.rows[key][row] if 0 <= row < len(self.rows[key]) else None

    def order(self):
        o = self.selected('orders') if self.where == 'orders' else None
        if o is None:
            self.notify('pick an order first', severity='warning')
        return o

    def on_data_table_row_highlighted(self, _e) -> None:
        self.show_detail()

    def on_tabbed_content_tab_activated(self, _e) -> None:
        self.show_detail()

    def show_detail(self) -> None:
        it, key = self.selected(), self.where
        lines: list[str] = []
        if it is not None and key == 'orders':
            try:
                t = compute(it)
                lines = [f'{line.qty.normalize():f} x {escape(line.name)}   {self.money(line.charge)}' for line in t.lines]
                lines.append(f'total {self.money(t.grand_total)}   paid {self.money(t.paid)}   balance {self.money(t.balance)}   [dim]margin {self.money(t.margin)}[/]')
            except Exception as exc:
                lines = [f'[red]{escape(str(exc))}[/]']
            lines += [f'[dim]{str(h.get("at", ""))[:16]}  {STATUS_LABELS.get(h.get("to"), "")}  {escape(str(h.get("note", "")))}[/]' for h in it.history[-3:]]
        elif it is not None and key == 'customers':
            lines = [escape(x) for x in (it.address.strip(), it.notes.strip()) if x]
        elif it is not None and key == 'catalog':
            lines = [escape(str(it.data.get('description') or ''))]
        self.query_one('#detail', Static).update('\n'.join(lines))

    def attempt(self, fn: Callable[[], Optional[str]]) -> None:
        try:
            said = fn()
        except ERRORS as exc:
            self.notify(str(exc), severity='error', timeout=8)
            return
        if said:
            self.notify(said)
        self.fill()

    # ── actions ──────────────────────────────────────────────────────────────────────────

    def action_refresh(self) -> None:
        self.fill()

    def action_all(self) -> None:
        self.every = not self.every
        self.fill()

    def edit_file(self, path: Path) -> None:
        editor = os.environ.get('VISUAL') or os.environ.get('EDITOR') or ('notepad' if os.name == 'nt' else 'vi')
        with self.suspend():
            subprocess.run([*shlex.split(editor), str(path)])
        self.fill()

    def action_edit(self) -> None:
        it = self.selected()
        self.edit_file(Path(it.path) if it is not None else self.ws.config_path)

    def on_data_table_row_selected(self, _e) -> None:
        self.action_edit()

    def action_new(self) -> None:
        if self.where == 'customers':

            def named(name: Optional[str]) -> None:
                if name:
                    path = self.ws.records('customers') / f'{slugify(name)}.md'
                    if path.exists():
                        self.notify(f'{name} is there already', severity='warning')
                        return
                    self.attempt(lambda: Customer(id=path.stem, name=name).save(path) and f'added {name}')

            self.push_screen(Ask('New customer: name'), named)
        elif self.where == 'orders':
            people = self.rows['customers']
            things = products(self.ws) if self.ws.enabled('catalog') else []

            def who(i: Optional[str]) -> None:
                if i is None:
                    return
                customer = people[int(i)] if i else None

                def what(n: Optional[str]) -> None:
                    if n is not None:
                        self.attempt(lambda: f'started {start_order(self.ws, things[int(n)] if n else None, customer).id}')

                self.push_screen(Pick('From', [('', 'Nothing: a blank order'), *((str(k), escape(p.title)) for k, p in enumerate(things))]), what)

            self.push_screen(Pick('Who is it for?', [('', 'No customer yet'), *((str(k), escape(c.name or c.id)) for k, c in enumerate(people))]), who)
        else:
            self.notify('catalog items are added in the window, or as files in records/catalog')

    def action_state(self) -> None:
        o = self.order()
        if o is None:
            return

        def chosen(status: Optional[str]) -> None:
            if not status:
                return

            def noted(note: Optional[str]) -> None:
                if note is not None:
                    self.attempt(lambda: (o.set_status(status, note), o.save()) and f'{o.id}: {STATUS_LABELS[status]}')

            self.push_screen(Ask('A note for the history, or nothing'), noted)

        self.push_screen(Pick(f'{o.id} is', [(s, STATUS_LABELS[s]) for s in STATUSES if s != o.status]), chosen)

    def action_payment(self) -> None:
        o = self.order()
        if o is None:
            return

        def typed(text: Optional[str]) -> None:
            if not text:
                return
            amount, _, how = text.partition(' ')

            def save() -> str:
                try:
                    value = to_decimal(amount.lstrip('$').replace(',', ''))
                except Exception:
                    raise ValueError(f'{amount!r} is not an amount') from None
                o.payments.append(Payment(dt.date.today(), value, how or self.ws.profile.payment_provider))
                o.save()
                return f'{o.id}: {self.money(compute(o).balance)} to pay'

            self.attempt(save)

        try:
            left = f'{compute(o).balance.quantize()}'
        except Exception:
            left = ''
        self.push_screen(Ask(f'Paid today on {o.id}: amount, then how', f'{left} {self.ws.profile.payment_provider}'.strip()), typed)

    def action_document(self) -> None:
        o = self.order()
        if o is not None:
            self.push_screen(Pick('Make', [(k, k.capitalize()) for k in ('quote', 'invoice', 'receipt', 'worksheet')]), lambda kind: self.make(o, kind) if kind else None)

    @work(thread=True, group='pdf')
    def make(self, order, kind: str) -> None:
        try:
            path = render(self.ws, order, kind)
        except Exception as exc:
            self.call_from_thread(self.notify, str(exc), severity='error', timeout=8)
            return
        self.call_from_thread(self.notify, str(path))
        webbrowser.open(Path(path).as_uri())

    @work(thread=True, group='check')
    def action_check(self) -> None:
        found = [f'{p.name}: {x}' for p in self.ws.plugins() for x in p.checks(self.ws)]

        def show() -> None:
            self.query_one('#tabs', TabbedContent).active = 'tab-output'
            for x in ['── check', *(found or ['nothing wrong'])]:
                self.query_one('#log', RichLog).write(x)

        self.call_from_thread(show)

    def action_website(self) -> None:
        if self.ws.has_site:
            self.exit('site')
        else:
            self.notify('this business has no website: turn it on with [plugins] enabled in business.toml')

    def action_open(self) -> None:
        known = []
        for folder in Settings.load().workspaces:
            try:
                known.append((folder, escape(Workspace.open(Path(folder)).display())))
            except WorkspaceError:
                continue

        def chosen(folder: Optional[str]) -> None:
            if folder:
                self.ws = Workspace.open(Path(folder))
                Settings.load().remember(self.ws.root)
                self.start()

        self.push_screen(Pick('Open a business', known), chosen)

    def action_help(self) -> None:
        self.push_screen(HelpScreen(books()))


def run(ws: Workspace) -> int:
    while True:
        app = ProprietorApp(ws)
        if app.run() != 'site':
            return 0
        ws = app.ws
        SiteApp(ws).run()
