#!/bin/sh
# Copy the built glyph set into the application.
#   scripts/vendor-glyphs.sh [path/to/glyphs]     default: ../glyphs
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${1:-$ROOT/../glyphs}"
SLUG="$(cd "$ROOT" && python3 -c 'import sys; sys.path.insert(0, "src"); from proprietor.identity import SLUG; print(SLUG)')"
(cd "$SRC" && python3 build.py)
DEST="$ROOT/src/$SLUG/assets/glyphs"
rm -rf "$DEST" && mkdir -p "$DEST"
cp -r "$SRC/dist/svg" "$DEST/svg"
cp "$SRC/dist/version" "$DEST/version"
echo "glyphs $(cat "$DEST/version"): $(ls "$DEST/svg" | wc -l) icons"
