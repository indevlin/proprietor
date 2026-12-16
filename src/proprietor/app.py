"""Entry point: the window when there are no arguments, else the command line."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if args:
        from .cli import main as command

        command(args)
        return
    from .gui.main import run

    sys.exit(run())


if __name__ == '__main__':
    main()
