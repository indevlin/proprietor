"""The documentation: this application's, and Pressroom's for everything about the website."""

from __future__ import annotations

from pathlib import Path

from pressroom import api
from pressroom.helpdocs import Book

from .identity import NAME
from .paths import bundled


def books() -> list[Book]:
    inside = bundled('docs')
    own = inside if inside.is_dir() else Path(__file__).resolve().parent.parent.parent / 'docs'
    site = api.book()
    site.title = 'The website'
    return [Book(own, NAME), site]
