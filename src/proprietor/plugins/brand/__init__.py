"""Brand: colours, fonts and logos in brand/, which the website, documents and logo tools all read."""

from __future__ import annotations

from indevlin.conduits.proprietor.brand import load, problems, start

from .. import Panel, Plugin


def _cli(args) -> int:
    from ...cli import _workspace

    ws = _workspace(args.workspace)
    brand = load(ws.brand_dir)
    if brand is None:
        raise SystemExit(f'no brand.toml in {ws.brand_dir}')
    if args.action == 'css':
        print(f'wrote {brand.write_css()}')
        return 0
    if args.action == 'check':
        found = problems(brand)
        for p in found:
            print(f'  ! {p}')
        print('every pair of colours is readable' if not found else f'{len(found)} problem(s)')
        return 1 if found else 0
    print(f'{brand.name}  {ws.brand_dir}')
    for k, v in {**brand.colors, **{f'font {k}': v for k, v in brand.fonts.items()}}.items():
        print(f'    {k:14} {v}')
    return 0


class BrandPlugin(Plugin):
    id = 'brand'
    name = 'Brand'
    summary = 'Colours, fonts and logos, shared by the website, documents and print.'
    glyph = 'palette'

    def initialise(self, ws) -> None:
        start(ws.brand_dir, ws.profile.name)

    def checks(self, ws) -> list[str]:
        brand = load(ws.brand_dir)
        if brand is None:
            return ['brand/brand.toml is missing']
        return problems(brand)

    def add_cli(self, sub) -> None:
        p = sub.add_parser('brand', help='show or check the colours and fonts', description='show or check the colours and fonts')
        p.add_argument('action', nargs='?', choices=['show', 'check', 'css'], default='show')
        p.set_defaults(func=_cli, needs_ws=False)

    def panels(self) -> list[Panel]:
        def factory(ws, window):
            from ...gui.brand_panel import BrandPanel

            return BrandPanel(ws, window)

        return [Panel('brand', 'Brand', 'palette', factory, 'Business', 20, 'Colours, fonts and logos')]


PLUGIN = BrandPlugin()
