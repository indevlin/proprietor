"""Work this application hands to Pressroom: a business's website is a Pressroom site in its site/ folder.

Where Pressroom is found is remembered in programs.json in this application's settings folder.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from indevlin.appkit import programs
from indevlin.conduits.pressroom import commands

from .paths import config_dir

MISSING = 'Pressroom builds, previews and publishes the website: install it from https://github.com/indevlin/pressroom/releases'


def pressroom() -> str:
    """The pressroom program, or '' when it isn't installed."""
    return programs.find(commands.PROGRAM, config_dir())


def run(ws, args: list[str], say: Optional[Callable[[str], None]] = None) -> int:
    """Pressroom on this business's site, to the end. Raises when Pressroom isn't installed."""
    found = pressroom()
    if not found:
        raise FileNotFoundError(MISSING)
    ws.sync_site()
    return programs.run(found, args, say, cwd=ws.root)


def start(ws, args: list[str], own: bool = True):
    """Pressroom left running on this business's site: its window (``own``), or a preview this program stops."""
    found = pressroom()
    if not found:
        raise FileNotFoundError(MISSING)
    ws.sync_site()
    return programs.start(found, args, cwd=ws.root, own=own)


def site(ws) -> Path:
    """The folder Pressroom opens: the business's own, with site/ in it."""
    return ws.root


__all__ = ['MISSING', 'commands', 'pressroom', 'run', 'site', 'start']
