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
from dataclasses import dataclass
from functools import lru_cache
from importlib.metadata import entry_points
from pathlib import Path
from typing import Callable, Optional

from ..identity import PLUGIN_GROUP

#: Bumped when the Plugin interface changes incompatibly.
API_VERSION = 1

BUILTIN = ("brand", "site", "catalog", "documents")


@dataclass
class Panel:
    """A page in the window's sidebar."""

    id: str
    title: str
    glyph: str
    factory: Callable  # (workspace, window) -> QWidget
    order: int = 50


@dataclass
class HomeBlock:
    """A section of a site's home page, rendered by template ``blocks/<id>.html``."""

    id: str
    title: str
    summary: str


class Plugin:
    id: str = ""
    name: str = ""
    summary: str = ""
    glyph: str = "package"
    requires: tuple[str, ...] = ()
    api: int = API_VERSION

    # -- files --------------------------------------------------------------

    def folder(self) -> Path:
        return Path(importlib.import_module(type(self).__module__).__file__).resolve().parent

    def template_dir(self) -> Optional[Path]:
        path = self.folder() / "templates"
        return path if path.is_dir() else None

    def static_dir(self) -> Optional[Path]:
        path = self.folder() / "static"
        return path if path.is_dir() else None

    # -- hooks (all optional) -------------------------------------------------

    def initialise(self, ws) -> None:
        """Create what a new workspace needs for this plugin."""

    def taxonomies(self, ws=None) -> dict[str, str]:
        """Extra site taxonomies, singular -> plural."""
        return {}

    def site_pages(self, ws, site) -> list:
        """Pages this plugin adds to the site (list of content.Page)."""
        return []

    def site_ready(self, builder) -> None:
        """After every page is collected and linked, before rendering."""

    def home_blocks(self) -> list[HomeBlock]:
        return []

    def shortcodes(self) -> dict[str, Callable]:
        return {}

    def site_helpers(self, builder) -> dict[str, Callable]:
        """Functions templates can call as ``site.<name>(...)``."""
        return {}

    def site_css(self, ws, site) -> list[str]:
        """Stylesheet URLs this plugin adds to every page, after brand.css."""
        return []

    def add_cli(self, sub) -> None:
        """Add subcommands to the argparse subparsers object."""

    def panels(self) -> list[Panel]:
        return []

    def checks(self, ws) -> list[str]:
        return []


class Registry:
    def __init__(self) -> None:
        self._plugins: dict[str, Plugin] = {}
        for name in BUILTIN:
            module = importlib.import_module(f".{name}", __name__)
            self.add(module.PLUGIN)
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

        for pid in ws.profile.plugins:
            visit(pid)
        return out


@lru_cache(maxsize=1)
def registry() -> Registry:
    return Registry()
