"""Catalog refresh and query logic."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

from .errors import CatalogError
from .models import Title

LOGGER = logging.getLogger(__name__)

DEFAULT_CATALOG_URL = "https://service.ravensburger.de/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien"
DEFAULT_CATALOG_LANGUAGE = "de_DE"


class CatalogRepository(Protocol):
    def upsert_title(self, title: Title) -> Title: ...

    def list_titles(self, search: str | None = None, category: str | None = None) -> list[Title]: ...

    def get_title(self, title_id: int) -> Title | None: ...

    def get_title_by_file_name(self, file_name: str) -> Title | None: ...


class CatalogParser(Protocol):
    def parse_catalog(self, html: str, source_url: str) -> list[Title]: ...

    def parse_catalog_links(self, html: str, source_url: str) -> list[str]: ...


class TextHttpClient(Protocol):
    def get_text(self, url: str) -> str: ...


class CatalogProvider(Protocol):
    source_name: str

    def fetch_titles(self, language: str = DEFAULT_CATALOG_LANGUAGE) -> list[Title]: ...


@dataclass(frozen=True)
class CatalogRefreshResult:
    source_url: str
    imported: int
    total: int


class CatalogService:
    def __init__(
        self,
        repository: CatalogRepository,
        parser: CatalogParser,
        http_client: TextHttpClient | None = None,
        catalog_provider: CatalogProvider | None = None,
        *,
        source_url: str = DEFAULT_CATALOG_URL,
        language: str = DEFAULT_CATALOG_LANGUAGE,
        max_detail_workers: int = 8,
    ) -> None:
        self.repository = repository
        self.parser = parser
        self.http_client = http_client
        self.catalog_provider = catalog_provider
        self.source_url = source_url
        self.language = language
        self.max_detail_workers = max_detail_workers

    def refresh(self, source_url: str | None = None) -> CatalogRefreshResult:
        if source_url is None and self.catalog_provider is not None:
            return self.refresh_from_api(language=self.language)
        return self.refresh_from_html_source(source_url=source_url)

    def refresh_from_api(self, *, language: str | None = None) -> CatalogRefreshResult:
        if self.catalog_provider is None:
            raise CatalogError("Für die API-Katalogaktualisierung ist kein API-Client konfiguriert.")
        selected_language = language or self.language
        source_name = f"{self.catalog_provider.source_name}/{selected_language}"
        LOGGER.info("refreshing catalog from %s", source_name)
        try:
            imported = self._import_titles(self.catalog_provider.fetch_titles(selected_language))
            total = len(self.repository.list_titles())
            LOGGER.info("catalog refresh imported %s titles, total %s", imported, total)
            return CatalogRefreshResult(source_url=source_name, imported=imported, total=total)
        except CatalogError:
            raise
        except Exception as exc:  # pragma: no cover - defensive boundary
            LOGGER.exception("catalog api refresh failed")
            raise CatalogError("Der API-Katalog konnte nicht aktualisiert werden.", detail=str(exc)) from exc

    def refresh_from_html_source(self, source_url: str | None = None) -> CatalogRefreshResult:
        if self.http_client is None:
            raise CatalogError("Für die Katalogaktualisierung ist kein HTTP-Client konfiguriert.")
        url = source_url or self.source_url
        LOGGER.info("refreshing catalog from %s", url)
        try:
            html = self.http_client.get_text(url)
            imported = self._import_html(html, source_url=url)
            links = self.parser.parse_catalog_links(html, url)
            LOGGER.info("catalog index contains %s detail links", len(links))
            imported += self._refresh_detail_links(links)
            total = len(self.repository.list_titles())
            LOGGER.info("catalog refresh imported %s titles, total %s", imported, total)
            return CatalogRefreshResult(source_url=url, imported=imported, total=total)
        except CatalogError:
            raise
        except Exception as exc:  # pragma: no cover - defensive boundary
            LOGGER.exception("catalog refresh failed")
            raise CatalogError(detail=str(exc)) from exc

    def refresh_from_html(self, html: str, *, source_url: str | None = None) -> CatalogRefreshResult:
        url = source_url or self.source_url
        imported = self._import_html(html, source_url=url)
        total = len(self.repository.list_titles())
        LOGGER.info("catalog refresh imported %s titles, total %s", imported, total)
        return CatalogRefreshResult(source_url=url, imported=imported, total=total)

    def _import_html(self, html: str, *, source_url: str) -> int:
        try:
            parsed_titles = self.parser.parse_catalog(html, source_url)
        except Exception as exc:
            LOGGER.exception("catalog parsing failed")
            raise CatalogError("Der Katalog konnte nicht aus der Webseite gelesen werden.", detail=str(exc)) from exc

        return self._import_titles(parsed_titles)

    def _refresh_detail_links(self, links: list[str]) -> int:
        if self.http_client is None or not links:
            return 0
        imported = 0
        workers = min(self.max_detail_workers, len(links))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="catalog-detail") as executor:
            futures = {executor.submit(self.http_client.get_text, link): link for link in links}
            for future in as_completed(futures):
                link = futures[future]
                try:
                    detail_html = future.result()
                    imported += self._import_html(detail_html, source_url=link)
                except Exception as exc:
                    LOGGER.warning("skipping catalog detail page %s: %s", link, exc)
        return imported

    def _import_titles(self, titles: Iterable[Title]) -> int:
        imported = 0
        for title in self._prepare_titles(titles):
            self.repository.upsert_title(title)
            imported += 1
        return imported

    def list_titles(self, search: str | None = None, category: str | None = None) -> list[Title]:
        return self.repository.list_titles(search=search, category=category)

    def get_title(self, title_id: int) -> Title | None:
        return self.repository.get_title(title_id)

    def get_title_by_file_name(self, file_name: str) -> Title | None:
        return self.repository.get_title_by_file_name(file_name)

    def ensure_title(self, title: Title) -> Title:
        return self.repository.upsert_title(next(self._prepare_titles([title])))

    def categories(self) -> list[str]:
        categories = {title.category for title in self.repository.list_titles() if title.category}
        return sorted(categories, key=str.casefold)

    def _prepare_titles(self, titles: Iterable[Title]) -> Iterable[Title]:
        for title in titles:
            if not title.file_name.lower().endswith(".gme"):
                continue
            external_key = title.external_key or self._external_key(title)
            yield Title(
                id=title.id,
                external_key=external_key,
                name=title.name.strip(),
                category=title.category.strip() or "Unbekannt",
                series=title.series.strip() if title.series else None,
                language=title.language,
                image_url=title.image_url.strip() if title.image_url else None,
                file_name=title.file_name.strip(),
                download_url=title.download_url.strip(),
                source_url=title.source_url.strip(),
                special_rule=title.special_rule,
                registration_required=title.registration_required,
                last_seen_at=title.last_seen_at,
            )

    def _external_key(self, title: Title) -> str:
        parsed = urlparse(title.download_url)
        stable = f"{parsed.netloc}{parsed.path}".casefold() or title.file_name.casefold()
        return hashlib.sha1(stable.encode("utf-8"), usedforsecurity=False).hexdigest()
