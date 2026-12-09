# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec. Use scripts/build.sh or scripts/build.ps1, which check
prerequisites, build, smoke-test and name the result."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(SPECPATH)))
from build_common import APP_NAME, BUNDLE_ID, ROOT, VERSION, analysis_kwargs  # noqa: E402

ICON_ICO = ROOT / "packaging" / "icons" / "app.ico"
ICON_ICNS = ROOT / "packaging" / "icons" / "app.icns"
icon = None
if sys.platform == "win32" and ICON_ICO.is_file():
    icon = str(ICON_ICO)
elif sys.platform == "darwin" and ICON_ICNS.is_file():
    icon = str(ICON_ICNS)

a = Analysis(**analysis_kwargs())
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name=APP_NAME,
    debug=False,
    strip=False,
    upx=False,           # UPX breaks signed Qt libraries
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=icon,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name=f"{APP_NAME}.app",
        icon=icon,
        bundle_identifier=BUNDLE_ID,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
        },
    )
