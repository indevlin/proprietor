import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import proprietor  # noqa: E402,F401  (puts the engine on the path)
