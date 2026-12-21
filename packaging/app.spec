# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec. Use scripts/build.sh or scripts/build.ps1, which check
prerequisites, build, smoke-test and name the result."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(SPECPATH)))
from build_common import APP_NAME, ROOT, analysis_kwargs  # noqa: E402

ICON_ICO = ROOT / "packaging" / "icons" / "app.ico"
icon = None
if sys.platform == "win32" and ICON_ICO.is_file():
    icon = str(ICON_ICO)

a = Analysis(**analysis_kwargs())

# On Linux fonts are found by the system's own libraries: older ones can't read a newer system's settings.
if sys.platform.startswith("linux"):
    a.binaries = [b for b in a.binaries if not Path(b[0]).name.startswith(("libfontconfig.so", "libfreetype.so", "libexpat.so"))]

pyz = PYZ(a.pure)
utf8 = [("X utf8", None, "OPTION")]  # files and output are UTF-8, whatever the system's own encoding
# On Windows the console goes away when nobody opened one: a double-click shows the window alone.
exe = EXE(
    pyz, a.scripts, utf8, a.binaries, a.datas, [], name=APP_NAME, icon=icon, upx=False, console=True,
    hide_console="hide-early" if sys.platform == "win32" else None)
