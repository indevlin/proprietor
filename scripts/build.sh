#!/usr/bin/env bash
#
# Build the application locally (Linux, then macOS).
#
#   ./scripts/build.sh            build into dist/
#   ./scripts/build.sh --deps     install requirements-dev.txt into that Python first
#   ./scripts/build.sh --clean    remove build/ and dist/ first
#
# Python: $PYTHON, else the active virtual environment, else python3 on PATH.
#
# Linux:  dist/<Name>-<version>-linux          (one executable)
#         dist/<Name>-<version>-linux.tar.gz   (with a .desktop file and icon)
# macOS:  dist/<Name>-<version>-macos.zip      (the .app)

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

CLEAN=0; DEPS=0
for arg in "$@"; do
    case "$arg" in
        --clean) CLEAN=1 ;;
        --deps)  DEPS=1 ;;
        -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 1 ;;
    esac
done

if [ -n "${PYTHON:-}" ]; then PY="$PYTHON"
elif [ -n "${VIRTUAL_ENV:-}" ]; then PY="$VIRTUAL_ENV/bin/python"
else PY="$(command -v python3)"; fi
[ -x "$PY" ] || { echo "error: no Python at '$PY'" >&2; exit 1; }

VERSION="$(tr -d '[:space:]' < version)"
NAME="$("$PY" -c 'import sys; sys.path.insert(0, "src"); from proprietor.identity import NAME; print(NAME)')"
SLUG="$("$PY" -c 'import sys; sys.path.insert(0, "src"); from proprietor.identity import SLUG; print(SLUG)')"
APP_ID="$("$PY" -c 'import sys; sys.path.insert(0, "src"); from proprietor.identity import APP_ID; print(APP_ID)')"
OS="$(uname -s)"
case "$OS" in Darwin) PLATFORM=macos ;; *) PLATFORM=linux ;; esac
echo "${NAME} ${VERSION} — building for ${PLATFORM} with ${PY}"

if [ "$CLEAN" -eq 1 ]; then rm -rf build dist; fi
if [ "$DEPS" -eq 1 ]; then "$PY" -m pip install -r requirements-dev.txt; fi

MISSING="$("$PY" - <<'PYEOF'
import importlib.util
mods = ["yaml", "jinja2", "markdown_it", "mdit_py_plugins", "PIL", "weasyprint", "PySide6", "textual", "rich", "paramiko", "PyInstaller"]
print(" ".join(m for m in mods if importlib.util.find_spec(m) is None))
PYEOF
)"
if [ -n "$MISSING" ]; then
    echo "error: ${PY} is missing: ${MISSING}" >&2
    echo "  ${PY} -m pip install -r requirements-dev.txt   (or rerun with --deps)" >&2
    exit 1
fi

if ! "$PY" -c "import weasyprint" 2>/dev/null; then
    echo "error: WeasyPrint cannot load its native libraries. Install them:" >&2
    if [ "$OS" = "Darwin" ]; then
        echo "  brew install pango gdk-pixbuf libffi" >&2
    else
        echo "  Arch:   sudo pacman -S pango gdk-pixbuf2" >&2
        echo "  Debian: sudo apt-get install libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0" >&2
    fi
    exit 1
fi
[ -f licenses/LGPL-3.0-only.txt ] || echo "warning: licenses/LGPL-3.0-only.txt missing (needed before distributing)" >&2

"$PY" -m PyInstaller packaging/app.spec --noconfirm --clean --workpath build/pyinstaller --distpath dist

BIN="dist/${NAME}"
[ "$OS" = "Darwin" ] && BIN="dist/${NAME}.app/Contents/MacOS/${NAME}"
echo "smoke test: ${BIN} --version"
if [ "$OS" = "Linux" ] && command -v xvfb-run >/dev/null; then OUT="$(xvfb-run -a "$BIN" --version)"; else OUT="$("$BIN" --version)"; fi
case "$OUT" in *"$VERSION"*) echo "  ok: $OUT" ;; *) echo "error: reported '$OUT', expected $VERSION" >&2; exit 1 ;; esac

STEM="${NAME}-${VERSION}-${PLATFORM}"
if [ "$OS" = "Darwin" ]; then
    (cd dist && rm -f "${STEM}.zip" && ditto -c -k --keepParent "${NAME}.app" "${STEM}.zip")
    echo "built dist/${STEM}.zip"
else
    mv -f "$BIN" "dist/${STEM}"
    PKG="build/package/${STEM}"
    rm -rf "$PKG" && mkdir -p "$PKG"
    cp "dist/${STEM}" "$PKG/${SLUG}"
    cp packaging/icons/app.png "$PKG/${APP_ID}.png"
    sed -e "s|@NAME@|${NAME}|g" -e "s|@EXEC@|${SLUG}|g" -e "s|@ICON@|${APP_ID}|g" \
        packaging/linux/app.desktop.in > "$PKG/${APP_ID}.desktop"
    cp packaging/linux/install.sh "$PKG/install.sh"
    tar -C build/package -czf "dist/${STEM}.tar.gz" "${STEM}"
    echo "built dist/${STEM} and dist/${STEM}.tar.gz"
fi
