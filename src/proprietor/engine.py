"""Finds the website engine: an installed pressroom, else vendor/pressroom in this checkout."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

VENDORED = Path(__file__).resolve().parent.parent.parent / "vendor" / "pressroom" / "src"


def ensure() -> None:
    if importlib.util.find_spec("pressroom") is not None:
        return
    if not (VENDORED / "pressroom").is_dir():
        raise SystemExit("vendor/pressroom is empty; run: git submodule update --init")
    sys.path.insert(0, str(VENDORED))
