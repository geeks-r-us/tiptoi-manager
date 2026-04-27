"""Local library inspection."""

from __future__ import annotations

import hashlib
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from .errors import FileSystemError
from .models import Download, DownloadStatus, Title


class LibraryRepository(Protocol):
    def list_downloads(self) -> list[Download]: ...

    def get_download_by_title_id(self, title_id: int) -> Download | None: ...

    def get_title_by_file_name(self, file_name: str) -> Title | None: ...

    def record_download(self, download: Download) -> Download: ...


class LibraryService:
    def __init__(self, repository: LibraryRepository, download_dir: Path) -> None:
        self.repository = repository
        self.download_dir = download_dir

    def list_downloads(self, *, existing_only: bool = True) -> list[Download]:
        downloads = self.repository.list_downloads()
        if existing_only:
            downloads = [download for download in downloads if download.local_path.exists()]
        return sorted(downloads, key=lambda download: download.local_path.name.casefold())

    def scan_download_directory(self) -> list[Download]:
        downloads: list[Download] = []
        if not self.download_dir.exists():
            return downloads
        for path in sorted(self.download_dir.glob("*.gme"), key=lambda item: item.name.casefold()):
            title = self.repository.get_title_by_file_name(path.name)
            if title is None or title.id is None:
                continue
            stat = path.stat()
            downloads.append(
                Download(
                    title_id=title.id,
                    local_path=path,
                    file_size=stat.st_size,
                    sha256=None,
                    downloaded_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
                    status=DownloadStatus.COMPLETED,
                )
            )
        return downloads

    def downloaded_title_ids(self) -> set[int]:
        return {
            download.title_id
            for download in self.list_downloads(existing_only=True)
            if download.status == DownloadStatus.COMPLETED
        }

    def import_title_from_device(self, title: Title, device_path: Path) -> Download:
        if title.id is None:
            raise FileSystemError("Der Titel muss im Katalog gespeichert sein.")
        file_name = self._safe_gme_name(title.file_name)
        source = device_path / file_name
        destination = self.download_dir / file_name
        temp_destination = destination.with_suffix(destination.suffix + ".part")
        if not source.exists() or not source.is_file():
            raise FileSystemError("Die Datei liegt nicht auf dem ausgewählten Stift.")
        try:
            self.download_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, temp_destination)
            os.replace(temp_destination, destination)
            download = Download(
                title_id=title.id,
                local_path=destination,
                file_size=destination.stat().st_size,
                sha256=self._sha256(destination),
                downloaded_at=datetime.now(tz=UTC),
                status=DownloadStatus.COMPLETED,
            )
            return self.repository.record_download(download)
        except OSError as exc:
            raise FileSystemError("Die Datei konnte nicht vom Stift gespeichert werden.", detail=str(exc)) from exc
        finally:
            temp_destination.unlink(missing_ok=True)

    def import_titles_from_device(self, titles: list[Title], device_path: Path) -> list[Download]:
        imported: list[Download] = []
        for title in titles:
            imported.append(self.import_title_from_device(title, device_path))
        return imported

    def _safe_gme_name(self, file_name: str) -> str:
        safe_name = Path(file_name).name
        if safe_name != file_name or not safe_name.lower().endswith(".gme"):
            raise FileSystemError("Aus Sicherheitsgründen werden nur .gme-Dateien importiert.")
        return safe_name

    def _sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
