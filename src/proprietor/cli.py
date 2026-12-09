"""The command line. Every command works on one workspace: the one given
with -w, else the one containing the current folder, else the last one
opened in the window."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .identity import NAME, SLUG
from .plugins import registry
from .settings import Settings
from .workspace import Workspace, WorkspaceError


def _workspace(arg: str | None) -> Workspace:
    try:
        if arg:
            return Workspace.open(Path(arg))
        found = Workspace.find(Path.cwd())
        if found:
            return found
        last = Settings.load().last
        if last:
            return Workspace.open(Path(last))
    except WorkspaceError as exc:
        raise SystemExit(str(exc))
    raise SystemExit("not inside a workspace; use -w FOLDER or run 'init'")


def cmd_init(args) -> int:
    plugins = args.plugins.split(",") if args.plugins else None
    ws = Workspace.create(Path(args.folder), args.name, kind=args.kind, plugins=plugins)
    Settings.load().remember(ws.root)
    print(f"created {ws.root} ({', '.join(ws.profile.plugins)})")
    return 0


def cmd_check(args, ws) -> int:
    issues = 0
    for plugin in ws.plugins():
        for problem in plugin.checks(ws):
            print(f"  ! [{plugin.id}] {problem}")
            issues += 1
    print(f"{ws.display()}: " + ("ok" if not issues else f"{issues} issue(s)"))
    return 1 if issues else 0


def cmd_plugins(args, ws) -> int:
    for p in registry().all():
        mark = "*" if p.id in ws.profile.plugins else " "
        print(f"{mark} {p.id:10s} {p.name:20s} {p.summary}")
    return 0


def cmd_migrate(args) -> int:
    from .migrate.hugo import migrate
    report = migrate(Path(args.source), Path(args.workspace), name=args.name, kind=args.kind,
                     brand_css=Path(args.brand_css) if args.brand_css else None)
    for line in report:
        print(line)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=SLUG, description=f"{NAME} {__version__}")
    ap.add_argument("-w", "--workspace", help="workspace folder")
    ap.add_argument("--version", action="version", version=f"{NAME} {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="make a new workspace")
    p.add_argument("folder")
    p.add_argument("name")
    p.add_argument("--kind", choices=["business", "personal"], default="business")
    p.add_argument("--plugins", help="comma-separated, e.g. brand,site,catalog")
    p.set_defaults(func=cmd_init, needs_ws=False)

    p = sub.add_parser("migrate-hugo", help="turn a Hugo site into a workspace")
    p.add_argument("source", help="the Hugo site folder")
    p.add_argument("workspace", help="the workspace folder (created or added to)")
    p.add_argument("--name", required=True)
    p.add_argument("--kind", choices=["business", "personal"], default="business")
    p.add_argument("--brand-css", help="the brand CSS file, if not mounted in hugo.yaml")
    p.set_defaults(func=cmd_migrate, needs_ws=False)

    p = sub.add_parser("check", help="look for problems")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("plugins", help="list features and which are on")
    p.set_defaults(func=cmd_plugins)

    for plugin in registry().all():
        plugin.add_cli(sub)
    return ap


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if getattr(args, "needs_ws", True):
        ws = _workspace(args.workspace)
        code = args.func(args, ws)
    else:
        code = args.func(args)
    sys.exit(code or 0)
