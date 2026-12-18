"""Entry point: the window when there are no arguments and a desktop to show it on, else the command line."""

from __future__ import annotations

import os
import sys


def main(argv: list[str] | None = None) -> None:
    from .cli import debug

    args = debug(sys.argv[1:] if argv is None else argv)
    linux = sys.platform.startswith('linux')
    if args or linux and not any(os.environ.get(name) for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'QT_QPA_PLATFORM')):
        from .cli import main as command

        command(args or ['--help'])
        return
    from .cli import cmd_gui

    class _Args:
        workspace = ''

    sys.exit(cmd_gui(_Args()))


if __name__ == '__main__':
    main()
