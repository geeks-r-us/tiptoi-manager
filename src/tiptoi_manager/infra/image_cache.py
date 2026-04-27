"""Local thumbnail cache for catalog images."""

from __future__ import annotations

import hashlib
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

LOGGER = logging.getLogger(__name__)


class ImageCache:
    def __init__(
        self,
        cache_dir: Path,
        *,
        max_workers: int = 8,
        allowed_domains: tuple[str, ...] = (
            "ravensburger.de",
            "ravensburger.org",
            "ravensburger.cloud",
        ),
    ) -> None:
        self.cache_dir = cache_dir
        self.max_workers = max_workers
        self.allowed_domains = allowed_domains

    def cached_path(self, image_url: str | None) -> Path | None:
        if not image_url:
            return None
        path = self._path_for_url(image_url)
        return path if path.exists() and path.stat().st_size > 0 else None

    def cache_many(self, items: dict[int, str]) -> dict[int, Path]:
        if not items:
            return {}
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        results: dict[int, Path] = {}
        pending = {
            title_id: image_url
            for title_id, image_url in items.items()
            if self.cached_path(image_url) is None
        }
        for title_id, image_url in items.items():
            cached = self.cached_path(image_url)
            if cached is not None:
                results[title_id] = cached

        workers = min(self.max_workers, len(pending))
        if workers <= 0:
            return results

        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="image-cache") as executor:
            futures = {
                executor.submit(self._download_image, image_url): title_id
                for title_id, image_url in pending.items()
            }
            for future in as_completed(futures):
                title_id = futures[future]
                try:
                    path = future.result()
                except Exception as exc:
                    LOGGER.warning("could not cache catalog image for title_id=%s: %s", title_id, exc)
                    continue
                if path is not None:
                    results[title_id] = path
        return results

    def _download_image(self, image_url: str) -> Path | None:
        self._validate_url(image_url)
        destination = self._path_for_url(image_url)
        if destination.exists() and destination.stat().st_size > 0:
            return destination
        temp_destination = destination.with_suffix(destination.suffix + ".part")
        try:
            import httpx

            with httpx.stream("GET", image_url, timeout=20.0, follow_redirects=True) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if not content_type.startswith("image/"):
                    LOGGER.warning("skipping non-image response for %s: %s", image_url, content_type)
                    return None
                with temp_destination.open("wb") as handle:
                    for chunk in response.iter_bytes():
                        if chunk:
                            handle.write(chunk)
            if temp_destination.stat().st_size <= 0:
                return None
            os.replace(temp_destination, destination)
            return destination
        finally:
            temp_destination.unlink(missing_ok=True)

    def _path_for_url(self, image_url: str) -> Path:
        parsed = urlparse(image_url)
        suffix = Path(parsed.path).suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            suffix = ".img"
        digest = hashlib.sha1(image_url.encode("utf-8"), usedforsecurity=False).hexdigest()
        return self.cache_dir / f"{digest}{suffix}"

    def _validate_url(self, image_url: str) -> None:
        parsed = urlparse(image_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("invalid image url")
        host = parsed.hostname
        if not any(host == domain or host.endswith(f".{domain}") for domain in self.allowed_domains):
            raise ValueError("image url is outside allowed Ravensburger domains")
