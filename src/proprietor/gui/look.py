"""The look: the shared palettes, light first."""

from __future__ import annotations

from indevlin.appkit.gui import style

from ..identity import app

style.use(default="light", icon_size=20)


def start(argv: list[str]):
    """The application object, with this look. Call it before importing the window, which reads the colours as it loads."""
    return style.start(argv, app())
