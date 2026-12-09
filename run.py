#!/usr/bin/env python3
"""Run from a checkout without installing: python run.py [command ...]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from proprietor.app import main  # noqa: E402

main()
