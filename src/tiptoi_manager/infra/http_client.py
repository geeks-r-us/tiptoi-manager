"""HTTP helpers used by catalog and download services."""

from __future__ import annotations

from pathlib import Path

from tiptoi_manager.core.errors import CatalogError, DownloadError


class HttpxClient:
    def __init__(self, *, timeout: float = 30.0) -> None:
        self.timeout = timeout

    def get_text(self, url: str) -> str:
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - dependency boundary
            raise CatalogError("httpx ist nicht installiert.") from exc

        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.get(url)
                response.raise_for_status()
                return response.text
        except httpx.HTTPError as exc:  # pragma: no cover - network boundary
            raise CatalogError("Die Katalog-Webseite ist nicht erreichbar.", detail=str(exc)) from exc

    def download_to_file(self, url: str, destination: Path) -> None:
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - dependency boundary
            raise DownloadError("httpx ist nicht installiert.") from exc

        try:
            with httpx.stream("GET", url, timeout=self.timeout, follow_redirects=True) as response:
                response.raise_for_status()
                with destination.open("wb") as handle:
                    for chunk in response.iter_bytes():
                        if chunk:
                            handle.write(chunk)
        except httpx.HTTPError as exc:  # pragma: no cover - network boundary
            raise DownloadError("Die Audiodatei ist nicht erreichbar.", detail=str(exc)) from exc

