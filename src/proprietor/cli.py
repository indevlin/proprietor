"""The command line. Every command works on one business: the one given with -w, else the one
the current folder is in, else the last one opened."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pressroom import api

from . import __version__
from .identity import NAME, SLUG
from .plugins import registry
from .settings import Settings
from .workspace import Workspace, WorkspaceError

#: Commands that are Pressroom's own, run on this business.
PASSED = {'catalog': 'catalog', 'brand': 'brand'}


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
    if args.words[:1] == ['help']:
        from pressroom.helpdocs import command

        return command(api.book(), args.words[1:], f'{SLUG} site')
    ws = _workspace(args.workspace)
    if not ws.has_site:
        raise SystemExit(f'{ws.display()} has no website: turn it on under Features')
    words = args.words or ['--help']
    if words[:1] == ['new'] and len(words) == 2:
        words = [*words, '--help']
    return api.command(ws, words, f'{SLUG} site', ws.display())


def cmd_passed(args, ws) -> int:
    if not ws.enabled(args.command) and args.command != 'brand':
        raise SystemExit(f'{ws.display()} has no {args.command}: turn it on under Features')
    return api.command(ws, [PASSED[args.command], *args.words], SLUG, ws.display())


def cmd_migrate(args) -> int:
    from .migrate.hugo import migrate

    for line in migrate(
        Path(args.source), Path(args.workspace), name=args.name, kind=args.kind, brand_css=Path(args.brand_css) if args.brand_css else None
    ):
        print(line)
    return 0


def cmd_help(args) -> int:
    from pressroom.helpdocs import command, show

    from .help import books

    own, site = books()
    if not args.words:
        command(own, [], SLUG)
        print(f'\nabout the website:  {SLUG} site help')
        return 0
    name = ' '.join(args.words)
    page = own.page(name) or site.page(name)
    if page:
        show(page.text)
        return 0
    found = [(b, hit) for b in (own, site) for hit in b.search(name)[:8]]
    for book, (page, heading, line) in found:
        print(f'{"site " if book is site else ""}{page.name}: {heading}\n    {line}')
    if not found:
        print(f'nothing about {name!r}')
    return 0 if found else 1


def debug(argv: list[str]) -> list[str]:
    """Takes --debug out of the arguments and, when it was there, starts the log."""
    from pressroom import debuglog

    from .identity import ENV_PREFIX
    from .paths import config_dir

    argv, wanted = debuglog.take(argv, ENV_PREFIX)
    if wanted is not None and not debuglog.active():
        debuglog.start(wanted, NAME, __version__, config_dir(), argv)
    return argv


def cmd_gui(args) -> int:
    from pressroom.gui import style

    from .identity import APP_ID, ENV_PREFIX, ORG

    style.start(sys.argv[:1], NAME, APP_ID, ORG, ENV_PREFIX)  # colours first: the window's modules read them as they load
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
    p = add('catalog', cmd_passed, 'list the catalog, or move older records into it', add_help=False)
    p.add_argument('words', nargs=argparse.REMAINDER)
    p = add('brand', cmd_passed, 'show or check the colours and fonts', add_help=False)
    p.add_argument('words', nargs=argparse.REMAINDER)
    p = add('site', cmd_site, "every website command: 'site' alone lists them", False, add_help=False)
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
