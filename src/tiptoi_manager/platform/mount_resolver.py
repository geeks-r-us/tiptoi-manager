"""Resolve and validate user-selected target paths."""

from __future__ import annotations

from pathlib import Path

from tiptoi_manager.core.errors import DeviceError


class MountResolver:
    def resolve(self, value: str | Path) -> Path:
        path = Path(value).expanduser()
        if not path.exists():
            raise DeviceError("Der ausgewählte Zielpfad existiert nicht.")
        if not path.is_dir():
            raise DeviceError("Der ausgewählte Zielpfad ist kein Ordner oder Laufwerk.")
        return path.resolve()

