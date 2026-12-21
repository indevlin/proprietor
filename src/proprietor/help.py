"""The documentation. The website's is Pressroom's, in its own Help."""

from __future__ import annotations

from pathlib import Path

from indevlin.appkit.helpdocs import Book

from .identity import NAME
from .paths import bundled


def books() -> list[Book]:
    inside = bundled('docs')
    own = inside if inside.is_dir() else Path(__file__).resolve().parent.parent.parent / 'docs'
    return [Book(own, NAME)]
