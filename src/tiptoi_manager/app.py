"""Application bootstrap and service wiring."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from tiptoi_manager.core.catalog_service import (
    CatalogService,
    DEFAULT_CATALOG_LANGUAGE,
    DEFAULT_CATALOG_URL,
)
from tiptoi_manager.core.download_service import DownloadService
from tiptoi_manager.core.library_service import LibraryService
from tiptoi_manager.core.rules_engine import RulesEngine
from tiptoi_manager.core.sync_service import SyncService
from tiptoi_manager.infra.http_client import HttpxClient
from tiptoi_manager.infra.image_cache import ImageCache
from tiptoi_manager.infra.logging_setup import configure_logging
from tiptoi_manager.infra.ravensburger_api import DEFAULT_CATALOG_API_URL, RavensburgerApiClient
from tiptoi_manager.infra.ravensburger_parser import RavensburgerParser
from tiptoi_manager.infra.sqlite_repo import SQLiteRepository
from tiptoi_manager.platform.app_paths import AppPaths, default_app_paths, portable_app_paths
from tiptoi_manager.platform.device_locator import DeviceLocator, get_device_locator
from tiptoi_manager.platform.mount_resolver import MountResolver


@dataclass(frozen=True)
class ApplicationServices:
    paths: AppPaths
    repository: SQLiteRepository
    catalog_service: CatalogService
    download_service: DownloadService
    library_service: LibraryService
    sync_service: SyncService
    rules_engine: RulesEngine
    image_cache: ImageCache
    device_locator: DeviceLocator
    mount_resolver: MountResolver
    log_file: Path


def create_services(
    *,
    paths: AppPaths | None = None,
    source_url: str = DEFAULT_CATALOG_URL,
    catalog_language: str = DEFAULT_CATALOG_LANGUAGE,
    catalog_mode: str = "api",
    log_level: str = "INFO",
) -> ApplicationServices:
    app_paths = (paths or default_app_paths()).ensure()
    log_file = configure_logging(app_paths.log_dir, level=log_level)
    repository = SQLiteRepository(app_paths.database_path)
    http_client = HttpxClient()
    parser = RavensburgerParser()
    rules_engine = RulesEngine()
    catalog_provider = (
        RavensburgerApiClient.from_environment()
        if catalog_mode == "api"
        else None
    )
    return ApplicationServices(
        paths=app_paths,
        repository=repository,
        catalog_service=CatalogService(
            repository=repository,
            parser=parser,
            http_client=http_client,
            catalog_provider=catalog_provider,
            source_url=source_url,
            language=catalog_language,
        ),
        download_service=DownloadService(
            repository=repository,
            downloader=http_client,
            download_dir=app_paths.download_dir,
        ),
        library_service=LibraryService(repository=repository, download_dir=app_paths.download_dir),
        sync_service=SyncService(repository=repository, rules_engine=rules_engine),
        rules_engine=rules_engine,
        image_cache=ImageCache(app_paths.cache_dir / "images"),
        device_locator=get_device_locator(),
        mount_resolver=MountResolver(),
        log_file=log_file,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tiptoi-manager")
    parser.add_argument(
        "--catalog-mode",
        choices=["api", "html"],
        default="api",
        help="Katalogquelle: Ravensburger-API oder HTML-Fallback",
    )
    parser.add_argument("--catalog-language", default=DEFAULT_CATALOG_LANGUAGE)
    parser.add_argument("--source-url", default=DEFAULT_CATALOG_URL, help="HTML-Katalogquelle im html-Modus")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--data-dir", type=Path, help="Portables Datenverzeichnis verwenden")
    parser.add_argument("--no-gui", action="store_true", help="Nur Services initialisieren und Pfade ausgeben")
    args = parser.parse_args(argv)

    paths = portable_app_paths(args.data_dir) if args.data_dir else None
    services = create_services(
        paths=paths,
        source_url=args.source_url,
        catalog_language=args.catalog_language,
        catalog_mode=args.catalog_mode,
        log_level=args.log_level,
    )
    if args.no_gui:
        print(f"Daten: {services.paths.data_dir}")
        print(f"Downloads: {services.paths.download_dir}")
        print(f"Datenbank: {services.paths.database_path}")
        print(f"Log: {services.log_file}")
        print(
            "Katalog: "
            + (
                f"{DEFAULT_CATALOG_API_URL}/{args.catalog_language}"
                if args.catalog_mode == "api"
                else args.source_url
            )
        )
        return 0

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            "PySide6 ist nicht installiert. Installiere die Projektabhängigkeiten mit "
            "`python -m pip install -e .`.",
            file=sys.stderr,
        )
        return 2

    from tiptoi_manager.ui.main_window import MainWindow

    qt_app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    qt_app.setApplicationName("tiptoi Manager")
    qt_app.setOrganizationName("tiptoi-manager")
    window = MainWindow(services)
    window.resize(1180, 760)
    window.show()
    return qt_app.exec()
