"""Entry point: the window by default, the command line with arguments."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] not in ("--gui",):
        from .cli import main as cli_main
        cli_main(args[1:] if args[0] == "--cli" else args)
        return
    from .gui.main import run
    sys.exit(run())


if __name__ == "__main__":
    main()
