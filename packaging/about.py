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
MODULES = ["yaml", "jinja2", "markdown_it", "weasyprint", "PySide6", "textual", "rich"]
#: What moves the application's own files, and commands the finished binary has to manage. {tmp} is an empty folder.
HOME = "PROPRIETOR_CONFIG_DIR"
TRIES = [["init", "{tmp}/shop", "Larkfield"], ["-w", "{tmp}/shop", "order", "--title", "Box", "--id", "one"], ["-w", "{tmp}/shop", "render", "one"], ["-w", "{tmp}/shop", "catalog"], ["-w", "{tmp}/shop", "brand", "check"], ["help", "start"]]
INCLUDE = ["README.md", "CHANGELOG.md", "LICENSE", "THIRD-PARTY-NOTICES.md", "licenses"]

NATIVE = {
    "linux": "Arch: sudo pacman -S pango\n  Debian: sudo apt-get install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0",
    "darwin": "brew install pango, and DYLD_FALLBACK_LIBRARY_PATH=$(brew --prefix)/lib",
    "win32": "install MSYS2, then pacman -S mingw-w64-ucrt-x86_64-pango, and add C:\\msys64\\ucrt64\\bin to PATH",
}


def check() -> str:
    """What else stops a build, if anything."""
    for kit in ("indevlin-appkit", "indevlin-conduits"):
        if not (ROOT / "vendor" / kit / "src" / "indevlin").is_dir():
            return f"vendor/{kit} is empty: git submodule update --init"
    if subprocess.run([sys.executable, "-c", "import weasyprint"], capture_output=True).returncode:
        return f"WeasyPrint cannot load its native libraries.\n  {NATIVE.get(sys.platform, NATIVE['linux'])}"
    return ""
