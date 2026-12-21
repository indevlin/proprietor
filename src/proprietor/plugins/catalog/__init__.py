"""Catalog: the things a business makes, sells or publishes, in categories, under records/catalog."""

from __future__ import annotations

from indevlin.conduits.proprietor.catalog import KINDS, Categories, items

from .. import Panel, Plugin


def problems(ws) -> list[str]:
    out = []
    cats = Categories.load(ws)
    static = ws.site_dir / 'static'
    for it in items(ws):
        name = it.path.relative_to(ws.records('catalog')).as_posix()
        if not it.category:
            out.append(f'{name}: no category, so it is not on the website')
            continue
        if it.category not in cats:
            out.append(f'{name}: category {it.category!r} is not in catalog.toml')
        if it.kind(cats) == 'software':
            icon = (it.data.get('software') or {}).get('icon')
            if icon and not (static / str(icon).lstrip('/')).is_file():
                out.append(f'{name}: icon {icon} not found in site/static')
        elif not it.draft:
            listing = it.data.get('listing') or {}
            if not (listing.get('price') or listing.get('price_from')):
                out.append(f"{name}: listed without a price (shows 'Price on request')")
    legacy = [d for d in ('software', 'products') if ws.records(d).is_dir() and any(ws.records(d).rglob('*.md'))]
    if legacy:
        out.append(f"records/{' and records/'.join(legacy)} not yet moved: run 'catalog migrate'")
    return out


def _cli(args) -> int:
    from indevlin.conduits.proprietor.catalog_migrate import migrate

    from ...cli import _workspace

    ws = _workspace(args.workspace)
    if not ws.enabled('catalog'):
        raise SystemExit(f'{ws.display()} has no catalog: turn it on under Features')
    if args.action == 'migrate':
        for line in migrate(ws, dry_run=args.dry_run):
            print(line)
        return 0
    cats, found = Categories.load(ws), items(ws)
    for cat in cats.all():
        print(f'{"  " * cat.depth}{cat.name}  {cats.url(cat.path)}' + (f'  [{KINDS.get(cats.kind_of(cat.path), "?")}]' if cat.depth == 0 else ''))
        for it in (i for i in found if i.category == cat.path):
            print(f'{"  " * (cat.depth + 1)}- {it.short}  {it.url(cats)}' + (f' [{KINDS[it.override]}]' if it.override else '') + (' (draft)' if it.draft else ''))
    for it in (i for i in found if not i.category):
        print(f'- {it.short}  (no category)')
    return 0


class CatalogPlugin(Plugin):
    id = 'catalog'
    name = 'Catalog'
    summary = 'Everything you make, sell or publish, in categories, each with its own page on your website.'
    glyph = 'store'

    def initialise(self, ws) -> None:
        ws.records('catalog').mkdir(parents=True, exist_ok=True)
        cats = Categories.load(ws)
        if not cats.tops():
            cats.ensure('Catalog', 'made-to-order')
            cats.save()

    def checks(self, ws) -> list[str]:
        return problems(ws)

    def add_cli(self, sub) -> None:
        p = sub.add_parser('catalog', help='list the catalog, or move older records into it', description='list the catalog, or move older records into it')
        p.add_argument('action', nargs='?', choices=['list', 'migrate'], default='list')
        p.add_argument('--dry-run', action='store_true', help='with migrate: say what would move, and move nothing')
        p.set_defaults(func=_cli, needs_ws=False)

    def panels(self) -> list[Panel]:
        def factory(ws, window):
            from ...gui.catalog_panel import CatalogPanel

            return CatalogPanel(ws, window)

        return [Panel('catalog', 'Catalog', 'store', factory, 'Sell', 30, 'What you make, sell or publish')]


PLUGIN = CatalogPlugin()
