"""The command line. Every command works on one business: the one given with -w, else the one
the current folder is in, else the last one opened."""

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
        raise SystemExit(str(exc)) from exc
    raise SystemExit(f'not inside a business; use -w FOLDER, or {SLUG} init')


def cmd_init(args) -> int:
    plugins = args.plugins.split(',') if args.plugins else None
    ws = Workspace.create(Path(args.folder), args.name, kind=args.kind, plugins=plugins)
    Settings.load().remember(ws.root)
    print(f'created {ws.root} ({", ".join(ws.profile.plugins)})')
    return 0


def cmd_list(_args) -> int:
    settings = Settings.load()
    for folder in settings.workspaces:
        try:
            name = Workspace.open(Path(folder)).display()
        except WorkspaceError:
            name = '(not there)'
        print(f'{"*" if folder == settings.last else " "} {name:28} {folder}')
    return 0


def cmd_check(_args, ws) -> int:
    issues = 0
    for plugin in ws.plugins():
        for problem in plugin.checks(ws):
            print(f'  ! [{plugin.id}] {problem}')
            issues += 1
    print(f'{ws.display()}: ' + ('ok' if not issues else f'{issues} issue(s)'))
    return 1 if issues else 0


def cmd_plugins(_args, ws) -> int:
    for p in registry().all():
        print(f'{"*" if p in ws.plugins() else " "} {p.id:10s} {p.name:20s} {p.summary}')
    return 0


def cmd_site(args) -> int:
    """Pressroom's commands, on this business's site: pressroom -s FOLDER WORDS."""
    from . import handoff

    found = handoff.pressroom()
    if not found:
        raise SystemExit(handoff.MISSING)
    if args.words[:1] == ['help']:
        from indevlin.appkit import programs

        return programs.run(found, ['help', *args.words[1:]])
    ws = _workspace(args.workspace)
    if not ws.has_site:
        raise SystemExit(f'{ws.display()} has no website: turn it on under Features')
    return handoff.run(ws, handoff.commands.command(handoff.site(ws), args.words or ['--help']))


def cmd_migrate(args) -> int:
    from .migrate.hugo import migrate

    for line in migrate(
        Path(args.source), Path(args.workspace), name=args.name, kind=args.kind, brand_css=Path(args.brand_css) if args.brand_css else None
    ):
        print(line)
    return 0


def cmd_help(args) -> int:
    from indevlin.appkit.helpdocs import command

    from .help import books

    code = command(books()[0], args.words, SLUG)
    if not args.words:
        print(f'\nabout the website:  {SLUG} site help')
    return code


def debug(argv: list[str]) -> list[str]:
    """Takes --debug out of the arguments and, when it was there, starts the log."""
    from indevlin.appkit import debuglog

    from .identity import ENV_PREFIX
    from .paths import config_dir

    argv, wanted = debuglog.take(argv, ENV_PREFIX)
    if wanted is not None and not debuglog.active():
        debuglog.start(wanted, NAME, __version__, config_dir(), argv)
    return argv


def cmd_gui(args) -> int:
    from .gui import look

    look.start(sys.argv[:1])  # colours first: the window's modules read them as they load
    from .gui.main import run

    return run(args.workspace or '')


def cmd_tui(args, ws) -> int:
    try:
        from .tui import run
    except ImportError as exc:
        raise SystemExit(f'the full-screen interface needs textual: pip install textual ({exc})') from exc
    return run(ws)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=SLUG, description=f'{NAME} {__version__}')
    ap.add_argument('-w', '--workspace', metavar='FOLDER', help="the business's folder")
    ap.add_argument('--version', action='version', version=f'{NAME} {__version__}')
    ap.add_argument('--debug', action='store_true', help='write everything it does to a log file to send with a bug report, credentials left out; --debug=FILE picks the file')
    sub = ap.add_subparsers(dest='command', required=True, metavar='COMMAND')

    def add(name: str, func, text: str, needs_ws: bool = True, **more):
        p = sub.add_parser(name, help=text, description=text, **more)
        p.set_defaults(func=func, needs_ws=needs_ws)
        return p

    add('gui', cmd_gui, 'the window', False)
    add('tui', cmd_tui, 'the full-screen interface')
    p = add('init', cmd_init, 'start a business in a folder', False)
    p.add_argument('folder')
    p.add_argument('name')
    p.add_argument('--kind', choices=['business', 'personal'], default='business')
    p.add_argument('--plugins', help='comma-separated: catalog, documents, site')
    add('list', cmd_list, 'the businesses this computer knows', False)
    for plugin in registry().all():
        if hasattr(plugin, 'add_cli'):
            plugin.add_cli(sub)
    p = add('site', cmd_site, "Pressroom's commands on the website: 'site' alone lists them", False, add_help=False)
    p.add_argument('words', nargs=argparse.REMAINDER)
    add('check', cmd_check, 'look for problems')
    add('plugins', cmd_plugins, 'the features, and which are on')
    p = add('migrate-hugo', cmd_migrate, 'turn a Hugo site into a business', False)
    p.add_argument('source', help='the Hugo site folder')
    p.add_argument('workspace', help='the business folder (created or added to)')
    p.add_argument('--name', required=True)
    p.add_argument('--kind', choices=['business', 'personal'], default='business')
    p.add_argument('--brand-css', help='the brand CSS file, if not mounted in hugo.yaml')
    p = add('help', cmd_help, 'read or search the documentation', False, add_help=False)
    p.add_argument('words', nargs='*', metavar='PAGE|WORDS')
    return ap


def main(argv: list[str] | None = None) -> None:
    argv = debug(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    try:
        code = args.func(args, _workspace(args.workspace)) if getattr(args, 'needs_ws', True) else args.func(args)
    except (WorkspaceError, OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    sys.exit(code or 0)
