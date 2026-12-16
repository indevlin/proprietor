"""Plugins: every feature beyond the workspace itself.

A plugin brings any of: record kinds, website sections and home-page
blocks, templates and static files for themes, shortcodes, command-line
commands, window panels, and checks. A workspace lists the plugins it uses
in business.toml under [plugins] enabled.

Built-in plugins live in this package. Others are found through the
``<slug>.plugins`` entry point group (see identity.PLUGIN_GROUP), each
pointing at a Plugin subclass.
"""

from __future__ import annotations

import importlib
from functools import lru_cache
from importlib.metadata import entry_points
from typing import Optional

from pressroom.api import Panel  # noqa: F401  (plugins import it from here)
from pressroom.plugin import HomeBlock, SitePlugin, built_in  # noqa: F401

from ..identity import PLUGIN_GROUP

#: Bumped when the Plugin interface changes incompatibly.
API_VERSION = 2

#: Features in the order the Features page lists them. The brand and the catalog are Pressroom's.
BUILTIN = ("brand", "catalog", "documents", "site")
FROM_PRESSROOM = ("brand", "catalog")
#: On for every business.
ALWAYS = ("brand",)


class Plugin(SitePlugin):
    """The site hooks (template_dir, taxonomies, site_pages, site_ready, site_helpers,
    site_css, write_assets, shortcodes, default_home) come from the engine."""

    id: str = ""
    name: str = ""
    summary: str = ""
    glyph: str = "package"
    requires: tuple[str, ...] = ()
    api: int = API_VERSION

    # -- hooks (all optional) -------------------------------------------------

    def add_cli(self, sub) -> None:
        """Add subcommands to the argparse subparsers object."""

    def panels(self) -> list[Panel]:
        """Pages for the sidebar; their group is a heading (Sell, Website, Business, or a new one)."""
        return []


class Registry:
    def __init__(self) -> None:
        self._plugins: dict[str, Plugin] = {}
        for name in BUILTIN:
            self.add(built_in(name) if name in FROM_PRESSROOM else importlib.import_module(f".{name}", __name__).PLUGIN)
        try:
            for ep in entry_points(group=PLUGIN_GROUP):
                try:
                    cls = ep.load()
                    plugin = cls() if isinstance(cls, type) else cls
                    if getattr(plugin, "api", 0) == API_VERSION:
                        self.add(plugin)
                except Exception:  # a broken add-on must not stop the app
                    continue
        except Exception:
            pass

    def add(self, plugin: Plugin) -> None:
        self._plugins[plugin.id] = plugin

    def all(self) -> list[Plugin]:
        return list(self._plugins.values())

    def get(self, plugin_id: str) -> Optional[Plugin]:
        return self._plugins.get(plugin_id)

    def for_workspace(self, ws) -> list[Plugin]:
        """Enabled plugins, with anything they require, in dependency order."""
        out: list[Plugin] = []

        def visit(pid: str) -> None:
            plugin = self._plugins.get(pid)
            if plugin is None or plugin in out:
                return
            for dep in plugin.requires:
                visit(dep)
            out.append(plugin)

        for pid in (*ALWAYS, *ws.profile.plugins):
            visit(pid)
        return out


@lru_cache(maxsize=1)
def registry() -> Registry:
    return Registry()
