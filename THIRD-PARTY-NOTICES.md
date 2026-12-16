# Third-party notices

Binary builds bundle the following components, each under its own licence.

## Qt for Python (PySide6) — LGPL v3

Copyright (C) The Qt Company Ltd. Dynamically linked: PyInstaller bundles
the Qt libraries as ordinary shared objects loaded at runtime, so they can
be replaced with another build of the same version. Put the licence texts
in `licenses/` (`LGPL-3.0-only.txt`, `GPL-3.0-only.txt`) before
distributing a binary; the build scripts warn when they are missing.

## WeasyPrint — BSD 3-Clause

Copyright (c) Simon Sapin and contributors. Binds to Pango, Cairo and
GDK-PixBuf (LGPL), dynamically linked.

## Jinja2, MarkupSafe — BSD 3-Clause · PyYAML — MIT · Pillow — MIT-CMU

## markdown-it-py, mdit-py-plugins — MIT

## Rich, Textual — MIT

## Paramiko — LGPL v2.1

Pure Python. Brings cryptography (Apache 2.0 or BSD), bcrypt and PyNaCl (Apache
2.0), and cffi (MIT). Put `LGPL-2.1-only.txt` in `licenses/` with the others.

## Pygments — BSD 2-Clause · tzdata — Apache 2.0
