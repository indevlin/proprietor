"""Application settings: which workspaces are known, which opened last."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from indevlin.conduits.common.toml import dumps

from .paths import settings_path


@dataclass
class Settings:
    workspaces: list[str] = field(default_factory=list)
    last: str = ""

    @classmethod
    def load(cls) -> "Settings":
        path = settings_path()
        if not path.is_file():
            return cls()
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        return cls(workspaces=[str(w) for w in data.get("workspaces", [])],
                   last=str(data.get("last", "")))

    def save(self) -> None:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dumps({"workspaces": self.workspaces, "last": self.last}), encoding="utf-8")

    def remember(self, folder: Path) -> None:
        key = str(Path(folder).expanduser().resolve())
        if key in self.workspaces:
            self.workspaces.remove(key)
        self.workspaces.insert(0, key)
        self.last = key
        self.save()

    def forget(self, folder: str) -> None:
        if folder in self.workspaces:
            self.workspaces.remove(folder)
        if self.last == folder:
            self.last = self.workspaces[0] if self.workspaces else ""
        self.save()
