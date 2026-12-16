"""Puts Pressroom, which everything about websites, the catalog and the brand comes from, on the path.

The copy in vendor/pressroom wins over an installed one. A built binary or an installed
package has it inside.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

VENDORED = Path(__file__).resolve().parent.parent.parent / 'vendor' / 'pressroom' / 'src'
#: The version of pressroom.api this application is written for.
API = 2


def ensure() -> None:
    if (VENDORED / 'pressroom').is_dir():
        if str(VENDORED) not in sys.path:
            sys.path.insert(0, str(VENDORED))
    elif importlib.util.find_spec('pressroom') is None:
        raise SystemExit('vendor/pressroom is empty; run: git submodule update --init')
    from pressroom import api

    api.require(API)
