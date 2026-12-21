#!/usr/bin/env python3
"""Run from a checkout without installing: python run.py [command ...]"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "src"), *(str(HERE / "vendor" / kit / "src") for kit in ("indevlin-appkit", "indevlin-conduits"))]

from proprietor.app import main  # noqa: E402

main()
