"""The window, the terminal interface and the commands, on a business made for the test."""

from __future__ import annotations

import asyncio
import os
import sys
from decimal import Decimal

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QDialog  # noqa: E402

from indevlin.appkit import programs  # noqa: E402
from indevlin.appkit.gui import threads  # noqa: E402
from indevlin.conduits.pressroom.site import SiteConfig  # noqa: E402

from proprietor.cli import main  # noqa: E402
from proprietor.gui.look import start  # noqa: E402
from proprietor.gui.main import MainWindow, outline  # noqa: E402
from proprietor.plugins.documents import customers, orders  # noqa: E402
from proprietor.recipes import products, start_order  # noqa: E402
from proprietor.records.models import Customer  # noqa: E402
from proprietor.records.totals import compute  # noqa: E402
from proprietor.workspace import Workspace  # noqa: E402

BOX = """---
format: 1
kind: item
category: Catalog
id: box
title: Pen box
listing: {price: 95}
materials: {walnut: {label: Walnut, cost: 10, markup: 2}}
lines: [{name: Pen box, costs: [{part: all, material: walnut, qty: 3}], time: [{name: Making, hours: 1, rate: 40}]}]
---
"""


#: Stands in for Pressroom: writes what it was asked to a file, and a problem when asked to check.
FAKE = """import sys
from pathlib import Path

words = sys.argv[1:]
with open(Path(__file__).parent / 'asked', 'a') as f:
    f.write(' '.join(words) + chr(10))
if 'check' in words:
    print('! about.md: no description')
print('pressroom did', *words)
"""


@pytest.fixture
def pressroom(tmp_path, monkeypatch):
    """Where the stand-in writes what it was asked. A .cmd on Windows, a shell script elsewhere."""
    monkeypatch.setenv('PROPRIETOR_CONFIG_DIR', str(tmp_path / 'config'))
    folder = tmp_path / 'bin'
    folder.mkdir()
    script = folder / 'pressroom.py'
    script.write_text(FAKE)
    if sys.platform == 'win32':
        tool = folder / 'pressroom.cmd'
        tool.write_text(f'@"{sys.executable}" "{script}" %*\n')
    else:
        tool = folder / 'pressroom'
        tool.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        tool.chmod(0o755)
    programs.remember(tmp_path / 'config', 'pressroom', str(tool))
    return folder / 'asked'


@pytest.fixture
def shop(tmp_path, monkeypatch, pressroom):
    monkeypatch.setenv('PROPRIETOR_CONFIG_DIR', str(tmp_path / 'config'))
    ws = Workspace.create(tmp_path / 'shop', 'Larkfield')
    (ws.records('catalog') / 'catalog').mkdir(parents=True, exist_ok=True)
    (ws.records('catalog') / 'catalog' / 'box.md').write_text(BOX)
    (ws.records('catalog') / 'catalog' / 'tray.md').write_text('---\nkind: item\ncategory: Catalog\ntitle: Tray\nlisting: {price: 30}\n---\n')
    Customer(id='hana', name='Hana Reyes', email='h@example.com').save(ws.records('customers') / 'hana.md')
    return ws


@pytest.fixture
def window(shop):
    start(['test'])
    w = MainWindow()
    assert w.open_folder(shop.root)
    yield w
    threads.wait()
    w.stop_preview()


def run(*args) -> int:
    with pytest.raises(SystemExit) as exc:
        main([str(a) for a in args])
    return exc.value.code


# ── pressroom ────────────────────────────────────────────────────────────────────────────


def test_the_website_is_handed_to_pressroom(window, shop, pressroom):
    from proprietor.gui import website

    window.go('website')
    panel = window.made['website']
    said = []
    window.job = lambda title, fn, done=None: fn(said.append, None)
    panel.check()
    assert pressroom.read_text().splitlines()[-1] == f'-s {shop.root} check' and said[0] == '! about.md: no description'
    cfg = SiteConfig.load(shop.site_dir / 'site.toml')
    cfg.deploy = {'target': '/srv/www'}
    cfg.save()
    import proprietor.gui.website as web

    web.confirm = lambda *a: True
    website.publish(window, shop)
    assert pressroom.read_text().splitlines()[-1] == f'-s {shop.root} push --yes'
    website.preview(window, shop)
    window.server.wait(10)
    assert pressroom.read_text().splitlines()[-1] == f'-s {shop.root} preview'


def test_checks_include_pressrooms(shop):
    from proprietor.gui.main import checks

    assert 'Website: about.md: no description' in checks(shop)


# ── orders ───────────────────────────────────────────────────────────────────────────────


def test_an_order_starts_from_a_recipe_or_a_price(shop):
    by_id = {p.id: p for p in products(shop)}
    box, tray = start_order(shop, by_id['box']), start_order(shop, by_id['tray'])
    assert compute(box).grand_total.amount == 100 and compute(box).materials_cost.amount == 30
    assert compute(tray).grand_total.amount == 30 and box.id != tray.id


# ── the window ───────────────────────────────────────────────────────────────────────────


def test_the_sidebar_follows_what_is_on(window, shop):
    assert [(h, [p.id for p in ps]) for h, ps in outline(shop)] == [
        ('', ['home']), ('Sell', ['orders', 'customers', 'catalog']), ('Website', ['website']), ('Business', ['business', 'brand', 'features']),
    ]
    for name in window.panels:
        window.go(name)
        assert 'cannot be shown' not in getattr(window.made[name], 'text', lambda: '')(), name
        assert threads.wait()
    window.go('features')
    window.made['features'].boxes['site'].click()
    threads.wait()
    assert not window.host.has_site and 'website' not in window.panels and list(window.panels) == ['home', 'orders', 'customers', 'catalog', 'business', 'brand', 'features']
    window.go('catalog')
    assert window.made['catalog'].f_listed.isHidden()
    window.go('features')
    window.made['features'].boxes['catalog'].click()
    threads.wait()
    window.go('orders')
    assert (shop.site_dir / 'site.toml').is_file()


def test_an_order_is_filled_in_and_moves_on(window, shop, monkeypatch):
    start_order(shop, products(shop)[0], Customer.load(shop.records('customers') / 'hana.md'))
    window.go('orders')
    panel = window.made['orders']
    assert 'Total $100.00' in panel.summary.text()
    panel.lines.item(0, 1).setText('2')
    panel.f_shipping.setText('15')
    panel.f_tax.setText('10')
    assert 'Total $236.50' in panel.summary.text() and panel.dirty
    panel.add_payment()
    assert panel.pays.item(0, 1).text() == '236.5' or panel.pays.item(0, 1).text() == '236.50'
    panel.pays.item(0, 1).setText('100')
    panel.f_note.setText('rang about the colour')
    assert panel.save()
    [o] = orders(shop)
    t = compute(o)
    assert (t.grand_total.amount, t.balance.amount) == (Decimal('236.5'), Decimal('136.5'))
    assert o.history[-1]['note'] == 'rang about the colour' and o.status == 'quote' and o.lines[0].costs
    panel.next_btn.click()
    [o] = orders(shop)
    assert o.status == 'accepted' and panel.next_btn.text() == 'Start the work' and panel.f_doc.currentData() == 'invoice'
    said = []
    monkeypatch.setattr('indevlin.appkit.gui.records.warn', lambda *a: said.append(a[2]))
    panel.lines.item(0, 2).setText('a lot')
    assert not panel.save() and 'a lot' in said[0]


def test_an_untouched_order_is_saved_as_it_was(window, shop):
    path = start_order(shop, products(shop)[0]).path
    window.go('orders')
    before = path.read_text()
    panel = window.made['orders']
    panel.show_item(panel.current)
    assert panel.save() and path.read_text() == before


def test_orders_are_a_tree_of_states(window, shop):
    window.go('orders')
    panel = window.made['orders']
    assert not panel.tree.nodes
    made = [start_order(shop, None, None, t) for t in ('One', 'Two', 'Three')]
    for o, year in zip(made[1:], (2024, 2025)):
        o.set_status('completed')
        o.opened = o.opened.replace(year=year, day=1)
        o.save()
    panel.reload()
    one, two = (panel.key_of(o) for o in made[:2])
    tree = {k: panel.tree.key(n.parent()) for k, n in panel.tree.nodes.items()}
    assert tree[one] == 'quote' and tree[two] == 'completed/2024' and tree['completed/2025'] == 'completed' and tree['canceled'] == ''
    assert panel.can_drop(one, 'building') and panel.can_drop(one, two) and not panel.can_drop(one, 'quote') and not panel.can_drop('quote', 'building')
    panel.drop(one, 'building')
    assert {o.title: o.status for o in orders(shop)}['One'] == 'building' and panel.current.history[-1]['to'] == 'building'
    assert panel.tree.key(panel.tree.nodes[one].parent()) == 'building' and panel.tree.row().key == one
    panel.search.setText('two')
    assert set(panel.tree.nodes) == {'completed', 'completed/2024', two}


def test_agreed_orders_keep_the_customers_details(window, shop):
    hana = Customer.load(shop.records('customers') / 'hana.md')
    quote, agreed = start_order(shop, None, hana, 'Quote'), start_order(shop, None, hana, 'Agreed')
    agreed.set_status('accepted')
    agreed.save()
    hana.email = 'new@example.com'
    hana.save()
    window.go('orders')
    panel = window.made['orders']
    for item in list(panel._items.values()):
        panel.show_item(item)
        assert panel.save()
    assert {o.title: o.customer.email for o in orders(shop)} == {'Quote': 'new@example.com', 'Agreed': 'h@example.com'}
    assert quote.id != agreed.id


def test_a_recipe_is_edited_in_the_catalog(window, shop, monkeypatch):
    window.go('catalog')
    panel = window.made['catalog']
    panel.show_item(next(i for i in panel._items.values() if i.title == 'Tray'))
    [section] = panel.extras
    from proprietor.gui import recipe

    def fill(dialog):
        dialog.text.setPlainText('lines: [{name: Tray, time: [{hours: 2, rate: 20}]}]')
        dialog.use()
        return QDialog.Accepted

    monkeypatch.setattr(recipe.CostsDialog, 'exec', fill)
    section.edit()
    assert '$40.00' in section.about.text() and panel.dirty and panel.save()
    assert compute(start_order(shop, next(p for p in products(shop) if p.title == 'Tray'))).grand_total.amount == 40


def test_help_has_every_page(window):
    window.help()
    [own] = window.help_window.books
    assert len(own.pages()) > 8
    for page in own.pages():
        assert window.help_window.open(page.name, 0)


# ── commands ─────────────────────────────────────────────────────────────────────────────


def test_commands(shop, capsys, monkeypatch, pressroom):
    monkeypatch.chdir(shop.root)
    assert run('order', '--product', 'box', '--customer', 'hana', '--id', 'A1') == 0 and run('status', 'A1', 'accepted', '--note', 'yes') == 0
    assert run('orders') == 0 and '$100.00' in capsys.readouterr().out
    assert run('customer', 'Otto') == 0 and {c.name for c in customers(shop)} == {'Hana Reyes', 'Otto'}
    assert run('site', 'build') == 0 and pressroom.read_text().split() == ['-s', str(shop.root), 'build']
    assert run('site', 'help', 'publishing') == 0 and pressroom.read_text().splitlines()[-1] == 'help publishing'
    capsys.readouterr()
    assert run('catalog', 'list') == 0 and 'Pen box' in capsys.readouterr().out and run('brand', 'check') == 0
    assert run('check') == 1 and 'no description' in capsys.readouterr().out
    assert run('help', 'sales', 'tax') == 0 and 'orders' in capsys.readouterr().out
    shop.profile.plugins = ['documents']
    shop.save()
    assert 'no website' in run('site', 'build') and run('check') == 0 and run('order', '--title', 'Repair') == 0


def test_a_pdf(shop):
    pytest.importorskip('weasyprint')
    from proprietor.plugins.documents import render

    path = render(shop, start_order(shop, products(shop)[0]), 'invoice')
    assert path.read_bytes().startswith(b'%PDF')


# ── the terminal interface ───────────────────────────────────────────────────────────────


def test_the_terminal_interface(shop):
    from textual.widgets import DataTable, Input

    from proprietor.tui import ProprietorApp

    async def steps():
        app = ProprietorApp(shop)
        async with app.run_test(size=(150, 44)) as pilot:
            await pilot.pause()
            await pilot.press('n')
            await pilot.pause()
            await pilot.press('down', 'enter')
            await pilot.pause()
            await pilot.press('down', 'enter')
            await pilot.pause()
            [o] = orders(shop)
            assert o.customer.name == 'Hana Reyes' and app.query_one('#orders', DataTable).row_count == 1
            await pilot.press('p')
            await pilot.pause()
            app.screen.query_one(Input).value = '$40 cash'
            await pilot.press('enter')
            await pilot.pause()
            await pilot.press('s')
            await pilot.pause()
            await pilot.press('enter')
            await pilot.pause()
            await pilot.press('enter')
            await pilot.pause()
            [o] = orders(shop)
            assert o.payments[0].amount == 40 and o.payments[0].method == 'cash' and o.status == 'accepted'
            await pilot.press('w')
            await pilot.pause()
        assert app.return_value == 'site'

    asyncio.run(steps())


def test_the_brand_is_on_without_being_listed(shop):
    shop.profile.plugins = [p for p in shop.profile.plugins if p != 'brand']
    shop.save()
    assert Workspace.open(shop.root).enabled('brand') and not Workspace.open(shop.root).enabled('nothing')
