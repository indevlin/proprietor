"""What scripts/build.py builds."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from proprietor.identity import APP_ID, NAME, SLUG  # noqa: E402

COMMAND = SLUG
ID = APP_ID
SUMMARY = "Your business: website, products, orders and brand"
CATEGORIES = "Office;Finance;"
OPENS = ""  # what the menu entry runs the command with
ICON = "packaging/icons/app.png"
SPEC = "packaging/app.spec"
VERSION_ARGS = ["--version"]
REQUIRES = ["-r", "requirements-dev.txt"]
MODULES = ["yaml", "jinja2", "markdown_it", "mdit_py_plugins", "PIL", "weasyprint", "PySide6", "textual", "rich", "paramiko"]
INCLUDE = ["README.md", "CHANGELOG.md", "LICENSE", "THIRD-PARTY-NOTICES.md", "licenses"]

NATIVE = {
    "linux": "Arch: sudo pacman -S pango gdk-pixbuf2\n  Debian: sudo apt-get install libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0",
    "darwin": "brew install pango gdk-pixbuf libffi",
    "win32": "install MSYS2, then pacman -S mingw-w64-x86_64-pango mingw-w64-x86_64-gdk-pixbuf2, and add C:\\msys64\\mingw64\\bin to PATH",
}


def check() -> str:
    """What else stops a build, if anything."""
    if not (ROOT / "vendor" / "pressroom" / "version").is_file():
        return "vendor/pressroom is empty: git submodule update --init"
    if subprocess.run([sys.executable, "-c", "import weasyprint"], capture_output=True).returncode:
        return f"WeasyPrint cannot load its native libraries.\n  {NATIVE.get(sys.platform, NATIVE['linux'])}"
    return ""
