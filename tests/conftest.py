import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), *(str(ROOT / "vendor" / kit / "src") for kit in ("indevlin-appkit", "indevlin-conduits"))]
