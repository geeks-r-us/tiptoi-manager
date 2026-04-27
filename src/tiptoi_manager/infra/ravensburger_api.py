"""Ravensburger tiptoi API client and catalog mapper."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any

from tiptoi_manager.core.catalog_service import DEFAULT_CATALOG_LANGUAGE
from tiptoi_manager.core.errors import CatalogError
from tiptoi_manager.core.models import Title

DEFAULT_OAUTH_URL = "https://oauth.ravensburger.com/oauth/token"
DEFAULT_CATALOG_API_URL = "https://ttapiv2.ravensburger.com/api/v2/catalog"

# Public OAuth client used by the current tiptoi manager v2 web/backend flow.
# Environment variables below override these values for deployments that should
# not depend on the public client credentials.
DEFAULT_CLIENT_ID = "tiptoi-manager-v2"
DEFAULT_CLIENT_SECRET = "CYmWkYyhY3traWuGd5cHcNV"


class RavensburgerApiClient:
    source_name = DEFAULT_CATALOG_API_URL

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        oauth_url: str = DEFAULT_OAUTH_URL,
        catalog_api_url: str = DEFAULT_CATALOG_API_URL,
        timeout: float = 30.0,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.oauth_url = oauth_url
        self.catalog_api_url = catalog_api_url.rstrip("/")
        self.timeout = timeout
        self.source_name = self.catalog_api_url
        self._token: str | None = None
        self._token_expires_at: datetime | None = None

    @classmethod
    def from_environment(cls, *, timeout: float = 30.0) -> "RavensburgerApiClient":
        return cls(
            client_id=os.environ.get("RAVENSBURGER_CLIENT_ID", DEFAULT_CLIENT_ID),
            client_secret=os.environ.get("RAVENSBURGER_CLIENT_SECRET", DEFAULT_CLIENT_SECRET),
            oauth_url=os.environ.get("RAVENSBURGER_OAUTH_URL", DEFAULT_OAUTH_URL),
            catalog_api_url=os.environ.get("RAVENSBURGER_CATALOG_API_URL", DEFAULT_CATALOG_API_URL),
            timeout=timeout,
        )

    def fetch_titles(self, language: str = DEFAULT_CATALOG_LANGUAGE) -> list[Title]:
        catalog = self.fetch_catalog(language)
        return titles_from_catalog(catalog, language=language, source_url=self.source_name)

    def fetch_catalog(self, language: str = DEFAULT_CATALOG_LANGUAGE) -> dict[str, Any]:
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - dependency boundary
            raise CatalogError("httpx ist nicht installiert.") from exc

        token = self._get_token()
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.get(
                    f"{self.catalog_api_url}/{language}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:  # pragma: no cover - network boundary
            raise CatalogError("Der Ravensburger-API-Katalog ist nicht erreichbar.", detail=str(exc)) from exc
        except ValueError as exc:
            raise CatalogError("Der Ravensburger-API-Katalog ist kein gültiges JSON.", detail=str(exc)) from exc

        if not isinstance(data, dict) or not isinstance(data.get("products"), list):
            raise CatalogError("Der Ravensburger-API-Katalog hat ein unerwartetes Format.")
        return data

    def _get_token(self) -> str:
        if (
            self._token is not None
            and self._token_expires_at is not None
            and self._token_expires_at > datetime.now(tz=UTC) + timedelta(seconds=30)
        ):
            return self._token

        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - dependency boundary
            raise CatalogError("httpx ist nicht installiert.") from exc

        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.post(
                    self.oauth_url,
                    data={"grant_type": "client_credentials"},
                    auth=(self.client_id, self.client_secret),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:  # pragma: no cover - network boundary
            raise CatalogError("Der Ravensburger-OAuth-Dienst ist nicht erreichbar.", detail=str(exc)) from exc
        except ValueError as exc:
            raise CatalogError("Die Ravensburger-OAuth-Antwort ist kein gültiges JSON.", detail=str(exc)) from exc

        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            raise CatalogError("Die Ravensburger-OAuth-Antwort enthält kein Zugriffstoken.")
        expires_in = data.get("expires_in")
        expires_seconds = expires_in if isinstance(expires_in, int) and expires_in > 0 else 300
        self._token = token
        self._token_expires_at = datetime.now(tz=UTC) + timedelta(seconds=expires_seconds)
        return token


def titles_from_catalog(
    catalog: dict[str, Any],
    *,
    language: str = DEFAULT_CATALOG_LANGUAGE,
    source_url: str = DEFAULT_CATALOG_API_URL,
) -> list[Title]:
    titles: list[Title] = []
    for product in catalog.get("products", []):
        if not isinstance(product, dict):
            continue
        product_id = _string_or_none(product.get("id"))
        name = _string_or_none(product.get("name")) or "Unbekannter Titel"
        categories = _string_list(product.get("categories"))
        category = categories[0] if categories else "Unbekannt"
        series = _string_or_none(product.get("series"))
        shop_url = _string_or_none(product.get("shopUrl")) or source_url
        image_url = _select_image_url(product.get("images"))
        special_rule = _special_rule(name, categories, series)

        for game_file in product.get("gameFiles", []):
            if not isinstance(game_file, dict):
                continue
            download_url = _string_or_none(game_file.get("url"))
            file_name = _string_or_none(game_file.get("fileName")) or _file_name_from_url(download_url)
            if not download_url or not file_name or not file_name.lower().endswith(".gme"):
                continue
            game_file_id = _string_or_none(game_file.get("id")) or file_name
            titles.append(
                Title(
                    external_key=f"ravensburger-api:{product_id or name}:{game_file_id}",
                    name=name,
                    category=category,
                    series=series,
                    language=language,
                    image_url=image_url,
                    file_name=file_name,
                    download_url=download_url,
                    source_url=shop_url,
                    special_rule=special_rule,
                    registration_required=False,
                    last_seen_at=datetime.now(tz=UTC),
                )
            )
    return titles


def _select_image_url(images: Any) -> str | None:
    if not isinstance(images, list):
        return None
    image_items = [image for image in images if isinstance(image, dict) and isinstance(image.get("url"), str)]
    if not image_items:
        return None
    for preferred_tag in ("thumb", "detail", "search"):
        for image in image_items:
            tags = image.get("tags")
            if isinstance(tags, list) and preferred_tag in tags:
                return image["url"]
    sorted_by_dimension = sorted(image_items, key=lambda image: _dimension_value(image.get("dimension")))
    return sorted_by_dimension[-1]["url"]


def _dimension_value(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _special_rule(name: str, categories: list[str], series: str | None) -> str | None:
    haystack = " ".join([name, series or "", *categories]).casefold()
    if (
        "wissen & quizzen" in haystack
        or "wissen und quizzen" in haystack
        or "quizzen & weetjes" in haystack
    ):
        return "wissen_und_quizzen"
    return None


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item.strip()]


def _string_or_none(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _file_name_from_url(url: str | None) -> str | None:
    if not url:
        return None
    return url.rsplit("/", maxsplit=1)[-1]
