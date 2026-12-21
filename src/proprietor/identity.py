"""The application's name and every string derived from it.

Nothing else in the code base spells the name out. scripts/rename.py
rewrites this file, the package directory and the packaging files.
"""

NAME = "Proprietor"
SLUG = "proprietor"
ORG = "Indevlin"
ORG_DOMAIN = "indevlin.com"

#: Entry point group third-party plugins register under.
PLUGIN_GROUP = f"{SLUG}.plugins"
#: Environment variable prefix (PROPRIETOR_CONFIG_DIR, ...).
ENV_PREFIX = SLUG.upper()
#: Reverse-domain id, used by the desktop entry and macOS bundle.
APP_ID = ".".join(reversed(ORG_DOMAIN.split("."))) + "." + SLUG


def app():
    """Who this application is, to the window and the debug log."""
    from indevlin.appkit import App

    from . import __version__
    from .legal import DISCLAIMER

    return App(NAME, __version__, org=ORG, env=ENV_PREFIX, app_id=APP_ID, about="Orders, documents, a catalog and a website for small businesses.", disclaimer=DISCLAIMER)
