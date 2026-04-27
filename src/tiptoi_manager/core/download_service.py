"""Download orchestration and local file bookkeeping."""

from __future__ import annotations

import hashlib
import logging
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

from .errors import DownloadError, FileSystemError
from .models import Download, DownloadStatus, Title

LOGGER = logging.getLogger(__name__)


class DownloadRepository(Protocol):
    def record_download(self, download: Download) -> Download: ...

    def get_download_by_title_id(self, title_id: int) -> Download | None: ...

    def list_downloads(self) -> list[Download]: ...


class BinaryDownloader(Protocol):
    def download_to_file(self, url: str, destination: Path) -> None: ...


@dataclass(frozen=True)
class DownloadResult:
    download: Download
    replaced_existing: bool


class DownloadService:
    def __init__(
        self,
        repository: DownloadRepository,
        downloader: BinaryDownloader,
        download_dir: Path,
        *,
        allowed_domains: tuple[str, ...] = ("ravensburger.de", "ravensburger.org", "ravensburger.cloud"),
    ) -> None:
        self.repository = repository
        self.downloader = downloader
        self.download_dir = download_dir
        self.allowed_domains = allowed_domains

    def download_title(self, title: Title) -> DownloadResult:
        if title.id is None:
            raise DownloadError("Der Titel muss vor dem Download im Katalog gespeichert sein.")
        self._validate_download_url(title.download_url)
        file_name = self._safe_file_name(title.file_name)
        destination = self.download_dir / file_name
        temp_destination = destination.with_suffix(destination.suffix + ".part")
        replaced_existing = destination.exists()

        try:
            self.download_dir.mkdir(parents=True, exist_ok=True)
            if temp_destination.exists():
                temp_destination.unlink()
            LOGGER.info("downloading %s to %s", title.download_url, destination)
            self.downloader.download_to_file(title.download_url, temp_destination)
            if temp_destination.stat().st_size <= 0:
                raise DownloadError("Die heruntergeladene Datei ist leer.")
            os.replace(temp_destination, destination)
            digest = self._sha256(destination)
            download = Download(
                title_id=title.id,
                local_path=destination,
                file_size=destination.stat().st_size,
                sha256=digest,
                downloaded_at=datetime.now(tz=UTC),
                status=DownloadStatus.COMPLETED,
            )
            recorded = self.repository.record_download(download)
            LOGGER.info("download completed for title_id=%s", title.id)
            return DownloadResult(download=recorded, replaced_existing=replaced_existing)
        except DownloadError:
            raise
        except OSError as exc:
            LOGGER.exception("download filesystem error")
            raise FileSystemError("Die Datei konnte nicht gespeichert werden.", detail=str(exc)) from exc
        except Exception as exc:  # pragma: no cover - external boundary
            LOGGER.exception("download failed")
            failed = Download(
                title_id=title.id,
                local_path=destination,
                file_size=0,
                sha256=None,
                downloaded_at=datetime.now(tz=UTC),
                status=DownloadStatus.FAILED,
                error_message=str(exc),
            )
            self.repository.record_download(failed)
            raise DownloadError(detail=str(exc)) from exc
        finally:
            if temp_destination.exists():
                temp_destination.unlink(missing_ok=True)

    def is_downloaded(self, title: Title) -> bool:
        if title.id is None:
            return False
        download = self.repository.get_download_by_title_id(title.id)
        return (
            download is not None
            and download.status == DownloadStatus.COMPLETED
            and download.local_path.exists()
        )

    def _validate_download_url(self, download_url: str) -> None:
        parsed = urlparse(download_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise DownloadError("Die Download-Adresse ist ungültig.")
        host = parsed.hostname or ""
        if not any(host == domain or host.endswith(f".{domain}") for domain in self.allowed_domains):
            raise DownloadError("Downloads sind nur von vorgesehenen Ravensburger-Quellen erlaubt.")

    def _safe_file_name(self, file_name: str) -> str:
        candidate = Path(file_name).name.strip()
        if not candidate or candidate in {".", ".."}:
            raise DownloadError("Der Dateiname des Titels ist ungültig.")
        if not candidate.lower().endswith(".gme"):
            raise DownloadError("Es werden nur .gme-Audiodateien unterstützt.")
        return candidate

    def _sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
