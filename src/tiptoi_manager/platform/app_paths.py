"""Platform-aware application directories."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    data_dir: Path
    config_dir: Path
    cache_dir: Path
    log_dir: Path
    download_dir: Path
    database_path: Path

    def ensure(self) -> "AppPaths":
        for path in (
            self.data_dir,
            self.config_dir,
            self.cache_dir,
            self.log_dir,
            self.download_dir,
            self.database_path.parent,
        ):
            path.mkdir(parents=True, exist_ok=True)
        return self


def default_app_paths(app_name: str = "tiptoi-manager") -> AppPaths:
    home = Path.home()
    if sys.platform == "win32":
        data_base = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        config_base = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        cache_base = data_base
        log_base = data_base
    elif sys.platform == "darwin":
        data_base = home / "Library" / "Application Support"
        config_base = data_base
        cache_base = home / "Library" / "Caches"
        log_base = home / "Library" / "Logs"
    else:
        data_base = Path(os.environ.get("XDG_DATA_HOME", home / ".local" / "share"))
        config_base = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
        cache_base = Path(os.environ.get("XDG_CACHE_HOME", home / ".cache"))
        log_base = Path(os.environ.get("XDG_STATE_HOME", home / ".local" / "state"))

    data_dir = data_base / app_name
    return AppPaths(
        data_dir=data_dir,
        config_dir=config_base / app_name,
        cache_dir=cache_base / app_name,
        log_dir=log_base / app_name / "logs",
        download_dir=data_dir / "downloads",
        database_path=data_dir / "tiptoi-manager.sqlite3",
    )


def portable_app_paths(data_dir: Path) -> AppPaths:
    data_dir = data_dir.expanduser().resolve()
    return AppPaths(
        data_dir=data_dir,
        config_dir=data_dir / "config",
        cache_dir=data_dir / "cache",
        log_dir=data_dir / "logs",
        download_dir=data_dir / "downloads",
        database_path=data_dir / "tiptoi-manager.sqlite3",
    )
