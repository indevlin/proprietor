"""Shared PyInstaller configuration, imported by the spec and the build scripts.

Qt: only QtCore, QtGui, QtWidgets and QtSvg are used; the rest of PySide6
is excluded by name. WeasyPrint's native libraries (Pango, Cairo,
GDK-PixBuf) come from the build machine.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "vendor" / "pressroom" / "src"))

from proprietor.identity import APP_ID, NAME, SLUG  # noqa: E402

APP_NAME = NAME
BUNDLE_ID = APP_ID
VERSION = (ROOT / "version").read_text().strip()
PACKAGE = ROOT / "src" / SLUG
ENGINE = ROOT / "vendor" / "pressroom"


def _optional(path: Path, target: str) -> list[tuple[str, str]]:
    return [(str(path), target)] if path.exists() else []


def data_files() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    items += _optional(ROOT / "version", ".")
    items += _optional(ROOT / "LICENSE", ".")
    items += _optional(ROOT / "THIRD-PARTY-NOTICES.md", ".")
    items += _optional(ROOT / "licenses", "licenses")
    # Templates, themes, icons: everything under the package that is not code.
    for package in (PACKAGE, ENGINE / "src" / "pressroom"):
        for path in package.rglob("*"):
            if path.is_file() and path.suffix not in (".py", ".pyc") and "__pycache__" not in path.parts:
                items.append((str(path), str(Path(package.name) / path.parent.relative_to(package))))
    items += _optional(ENGINE / "version", "pressroom")
    items += [(str(p), "pressroom/docs") for p in sorted((ENGINE / "docs").glob("*.md"))]
    items += [(str(p), f"{SLUG}/docs") for p in sorted((ROOT / "docs").glob("*.md"))]
    items += collect_data_files("textual") + collect_data_files("tzdata")
    items += collect_data_files("weasyprint")
    return items


QT_EXCLUDES = [f"PySide6.{m}" for m in (
    "Qt3DAnimation", "Qt3DCore", "Qt3DExtras", "Qt3DInput", "Qt3DLogic", "Qt3DRender", "QtBluetooth",
    "QtCharts", "QtDataVisualization", "QtDesigner", "QtHelp", "QtLocation", "QtMultimedia",
    "QtMultimediaWidgets", "QtNetworkAuth", "QtNfc", "QtOpenGL", "QtOpenGLWidgets", "QtPositioning",
    "QtQml", "QtQuick", "QtQuick3D", "QtQuickControls2", "QtQuickWidgets", "QtRemoteObjects", "QtScxml",
    "QtSensors", "QtSerialPort", "QtSpatialAudio", "QtSql", "QtStateMachine", "QtTest", "QtTextToSpeech",
    "QtWebChannel", "QtWebEngineCore", "QtWebEngineQuick", "QtWebEngineWidgets", "QtWebSockets", "QtPdf",
    "QtPdfWidgets")]

EXCLUDES = QT_EXCLUDES + ["IPython", "matplotlib", "numpy", "pandas", "pytest", "scipy", "tkinter", "playwright"]


def hidden_imports() -> list[str]:
    # Plugins and panels are imported by name at run time.
    found = [m for package in (SLUG, "pressroom", "weasyprint", "textual", "rich", "paramiko") for m in collect_submodules(package)]
    return found + [
        "mdit_py_plugins.anchors", "mdit_py_plugins.deflist", "mdit_py_plugins.footnote",
        "mdit_py_plugins.attrs", "PySide6.QtSvg"]


def launcher() -> Path:
    """A top-level entry script: the package's own __main__ uses relative
    imports, which a frozen build cannot run as a script."""
    path = ROOT / "build" / "launch.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"from {SLUG}.app import main\n\nmain()\n", encoding="utf-8")
    return path


def analysis_kwargs() -> dict:
    return {
        "scripts": [str(launcher())],
        "pathex": [str(ROOT / "src"), str(ENGINE / "src")],
        "binaries": [],
        "datas": data_files(),
        "hiddenimports": hidden_imports(),
        "hookspath": [],
        "hooksconfig": {},
        "runtime_hooks": [],
        "excludes": EXCLUDES,
        "noarchive": False,
        "optimize": 0,
    }
