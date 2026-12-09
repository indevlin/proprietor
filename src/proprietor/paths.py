"""Per-user locations, by platform."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .identity import ENV_PREFIX, NAME, SLUG


def config_dir() -> Path:
    override = os.environ.get(f"{ENV_PREFIX}_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / NAME
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / SLUG


def settings_path() -> Path:
    return config_dir() / "settings.toml"


def bundled(*parts: str) -> Path:
    """A file shipped inside the package (works from a frozen build too)."""
    here = Path(__file__).resolve().parent
    candidate = here.joinpath(*parts)
    meipass = getattr(sys, "_MEIPASS", None)
    if not candidate.exists() and meipass:
        candidate = Path(meipass, SLUG, *parts)
    return candidate
