#!/usr/bin/env python3
"""Rename the application.

    python scripts/rename.py --dry-run "Ledgerline"     show what would change
    python scripts/rename.py "Ledgerline"               do it

Rewrites src/<slug>/identity.py (NAME, SLUG), moves the package folder,
and replaces the old slug in pyproject.toml, the build scripts, tests and
docs. Code inside the package uses relative imports and reads every
user-visible name from identity.py, so nothing else needs touching.

Afterwards: the per-user settings folder follows the new name
(~/.config/<slug>/); move the old one across to keep the list of recent
workspaces. Workspaces themselves (business.toml and the rest) do not
change.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {".py", ".toml", ".md", ".sh", ".ps1", ".spec", ".in", ".txt", ".cfg", ".yml", ".yaml"}
SKIP = {".git", "build", "dist", ".venv", "__pycache__", "vendor"}


def current() -> tuple[str, str]:
    pkg = next(p for p in (ROOT / "src").iterdir() if (p / "identity.py").is_file())
    text = (pkg / "identity.py").read_text()
    name = re.search(r'^NAME = "([^"]+)"', text, re.M).group(1)
    slug = re.search(r'^SLUG = "([^"]+)"', text, re.M).group(1)
    return name, slug


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("name", help="the new display name, e.g. Ledgerline")
    ap.add_argument("--slug", help="the new package/command name (default: lower-cased name)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    old_name, old_slug = current()
    new_name = args.name
    new_slug = args.slug or re.sub(r"[^a-z0-9]", "", new_name.lower())
    if not new_slug.isidentifier():
        print(f"{new_slug!r} is not a valid package name; pass --slug")
        return 1
    print(f"{old_name} ({old_slug}) -> {new_name} ({new_slug})")
    changes = []
    for path in ROOT.rglob("*"):
        if any(part in SKIP for part in path.relative_to(ROOT).parts) or not path.is_file():
            continue
        if path.suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        new = re.sub(rf"\b{re.escape(old_slug)}\b", new_slug, text)
        new = re.sub(rf"\b{re.escape(old_slug.upper())}\b", new_slug.upper(), new)
        new = re.sub(rf"\b{re.escape(old_name)}\b", new_name, new)
        if new != text:
            changes.append((path, new))
    for path, _ in changes:
        print(f"  edit {path.relative_to(ROOT)}")
    pkg = ROOT / "src" / old_slug
    print(f"  move src/{old_slug} -> src/{new_slug}")
    if args.dry_run:
        print("dry run: nothing written")
        return 0
    for path, new in changes:
        path.write_text(new, encoding="utf-8")
    pkg.rename(ROOT / "src" / new_slug)
    print("done. Check with: python run.py --version && python -m pytest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
