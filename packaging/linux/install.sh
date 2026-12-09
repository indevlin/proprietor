#!/bin/sh
# Install for the current user: ~/.local/bin, the menu entry and the icon.
set -e
cd "$(dirname "$0")"
EXE="$(ls | grep -v '\.' | head -n1)"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/512x512/apps"
install -m 755 "$EXE" "$HOME/.local/bin/$EXE"
for f in *.desktop; do install -m 644 "$f" "$HOME/.local/share/applications/$f"; done
for f in *.png; do install -m 644 "$f" "$HOME/.local/share/icons/hicolor/512x512/apps/$f"; done
echo "installed $EXE to ~/.local/bin"
