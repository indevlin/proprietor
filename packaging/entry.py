"""Where the built binary starts."""

import os
import sys

if getattr(sys, "frozen", False):
    # Child processes (ssh, git, $EDITOR) get the caller's library path, not the bundle's.
    original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is None:
        os.environ.pop("LD_LIBRARY_PATH", None)
    else:
        os.environ["LD_LIBRARY_PATH"] = original

from proprietor.app import main  # noqa: E402

main()
