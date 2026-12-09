"""Brand: one palette, font set and logo set for site, documents and print."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from .. import Panel, Plugin
from .model import BRAND_FILE, Brand, problems


def load(ws) -> Optional[Brand]:
    path = ws.brand_dir / BRAND_FILE
    return Brand.load(path) if path.is_file() else None


class BrandPlugin(Plugin):
    id = "brand"
    name = "Brand"
    summary = "Colours, fonts and logos, shared by the website, documents and print."
    glyph = "palette"

    def initialise(self, ws) -> None:
        folder = ws.brand_dir
        (folder / "logo").mkdir(parents=True, exist_ok=True)
        (folder / "fonts").mkdir(exist_ok=True)
        if not (folder / BRAND_FILE).exists():
            from .model import DEFAULTS
            b = Brand(name=ws.profile.name, colors=dict(DEFAULTS),
                      fonts={"primary": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                             "mono": "ui-monospace, SFMono-Regular, monospace"})
            b.save(folder / BRAND_FILE)
            b.write_css()

    def write_assets(self, ws, builder) -> None:
        brand = load(ws)
        if brand is None:
            builder.warn("brand/brand.toml not found: the site uses the theme's fallback colours")
            return
        builder._write("res/brand.css", brand.css())
        if brand.faces:
            builder._write("res/fonts.css", brand.fonts_css())
            for f in brand.faces:
                src = brand.folder / "fonts" / f.file
                if src.is_file():
                    builder._write(f"fonts/{f.file}", src.read_bytes(), binary=True)
                else:
                    builder.warn(f"font file missing: brand/fonts/{f.file}")
            for lic in (brand.folder / "fonts").glob("LICENSE*"):
                builder._write(f"fonts/{lic.name}", lic.read_bytes(), binary=True)

    def checks(self, ws) -> list[str]:
        brand = load(ws)
        if brand is None:
            return ["brand/brand.toml is missing"]
        return problems(brand)

    def add_cli(self, sub) -> None:
        p = sub.add_parser("brand", help="show, check or rebuild the brand files")
        p.add_argument("action", choices=["show", "check", "css"], nargs="?", default="show")
        p.set_defaults(func=_cli)

    def panels(self) -> list[Panel]:
        def factory(ws, window):
            from .panel import BrandPanel
            return BrandPanel(ws, window)
        return [Panel("brand", "Brand", "palette", factory, order=80)]


def _cli(args, ws) -> int:
    brand = load(ws)
    if brand is None:
        print("no brand/brand.toml in this workspace")
        return 1
    if args.action == "css":
        print(f"wrote {brand.write_css()}")
    elif args.action == "check":
        issues = problems(brand)
        for i in issues:
            print(f"  ! {i}")
        print("brand ok" if not issues else f"{len(issues)} issue(s)")
        return 1 if issues else 0
    else:
        print(brand.name)
        for k, v in brand.colors.items():
            print(f"  {k:12} {v}")
        for k, v in brand.fonts.items():
            print(f"  font-{k:7} {v}")
    return 0


PLUGIN = BrandPlugin()
