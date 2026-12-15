"""Small-business management: records, documents, brand and website."""

from pathlib import Path
import sys

from .engine import ensure
from .identity import NAME, SLUG

ensure()


def _read_version() -> str:
    candidates = [Path(__file__).resolve().parent.parent.parent / "version",
                  Path(__file__).resolve().parent / "version"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "version")
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()
    return "0"


__version__ = _read_version()
__all__ = ["NAME", "SLUG", "__version__"]
