"""Parser for Ravensburger service pages containing .gme download links."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlparse

from tiptoi_manager.core.models import Title


@dataclass(frozen=True)
class _Link:
    href: str
    text: str
    title: str | None
    image_url: str | None
    category: str


class _TiptoiHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[_Link] = []
        self._current_href: str | None = None
        self._current_title: str | None = None
        self._current_image_url: str | None = None
        self._current_text: list[str] = []
        self._current_heading: list[str] = []
        self._in_heading = False
        self._last_heading = "Unbekannt"
        self.page_title: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag.lower() == "a" and attributes.get("href"):
            self._current_href = attributes["href"]
            self._current_title = attributes.get("title")
            self._current_image_url = None
            self._current_text = []
        if tag.lower() == "img" and self._current_href and attributes.get("alt"):
            self._current_text.append(attributes["alt"] or "")
        if tag.lower() == "img" and self._current_href and attributes.get("src"):
            self._current_image_url = attributes["src"]
        if tag.lower() in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._in_heading = True
            self._current_heading = []

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower == "a" and self._current_href:
            text = _squash(" ".join(self._current_text))
            if ".gme" in self._current_href.casefold():
                self.links.append(
                    _Link(
                        href=self._current_href,
                        text=text,
                        title=self._current_title,
                        image_url=self._current_image_url,
                        category=self._last_heading,
                    )
                )
            self._current_href = None
            self._current_title = None
            self._current_image_url = None
            self._current_text = []
        if lower in {"h1", "h2", "h3", "h4", "h5", "h6"} and self._in_heading:
            heading = _squash(" ".join(self._current_heading))
            if heading:
                if lower == "h1" and self.page_title is None:
                    self.page_title = heading
                self._last_heading = heading
            self._in_heading = False
            self._current_heading = []

    def handle_data(self, data: str) -> None:
        if self._current_href:
            self._current_text.append(data)
        if self._in_heading:
            self._current_heading.append(data)


class RavensburgerParser:
    def parse_catalog(self, html: str, source_url: str) -> list[Title]:
        parser = _TiptoiHtmlParser()
        parser.feed(html)

        titles: list[Title] = []
        seen: set[str] = set()
        for link in parser.links:
            download_url = urljoin(source_url, link.href)
            file_name = _file_name_from_url(download_url)
            key = download_url.casefold()
            if not file_name.lower().endswith(".gme") or key in seen:
                continue
            seen.add(key)
            display_name = _display_name(link, file_name, parser.page_title)
            image_url = urljoin(source_url, link.image_url) if link.image_url else None
            titles.append(
                Title(
                    external_key=None,
                    name=display_name,
                    category=_category_from_source_url(source_url) or _category(link.category),
                    series=_series(display_name),
                    language="de",
                    image_url=image_url,
                    file_name=file_name,
                    download_url=download_url,
                    source_url=source_url,
                    special_rule=_special_rule(display_name, link.category),
                    registration_required=_registration_required(display_name, link.category),
                    last_seen_at=datetime.now(tz=UTC),
                )
            )
        return titles

    def parse_catalog_links(self, html: str, source_url: str) -> list[str]:
        source_path = unquote(urlparse(source_url).path).rstrip("/")
        links: list[str] = []
        seen: set[str] = set()
        anchor_parser = _AllLinksParser()
        anchor_parser.feed(html)
        for href, text in anchor_parser.links:
            absolute = urljoin(source_url, href)
            parsed = urlparse(absolute)
            decoded_path = unquote(parsed.path)
            if parsed.netloc != urlparse(source_url).netloc:
                continue
            if not decoded_path.startswith(source_path + "/"):
                continue
            if not _looks_like_audio_detail_link(decoded_path, text):
                continue
            if absolute in seen:
                continue
            seen.add(absolute)
            links.append(absolute)
        return links


class _AllLinksParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._current_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag.lower() == "a" and attributes.get("href"):
            self._current_href = attributes["href"]
            self._current_text = []
        if tag.lower() == "img" and self._current_href and attributes.get("alt"):
            self._current_text.append(attributes["alt"] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._current_href:
            self.links.append((self._current_href, _squash(" ".join(self._current_text))))
            self._current_href = None
            self._current_text = []

    def handle_data(self, data: str) -> None:
        if self._current_href:
            self._current_text.append(data)


def _file_name_from_url(url: str) -> str:
    path = urlparse(url).path
    return unquote(path.rsplit("/", maxsplit=1)[-1])


def _display_name(link: _Link, file_name: str, page_title: str | None = None) -> str:
    if link.text and not link.text.casefold().startswith("produktbild"):
        raw = link.text
    else:
        raw = page_title or link.text or link.title or file_name
    raw = re.sub(r"^Produktbild des\s+", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bBitte hier klicken.*$", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bmit der Artikelnummer\b", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bdownload\b", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\.gme\b", "", raw, flags=re.IGNORECASE)
    raw = raw.replace("tiptoi®", "tiptoi")
    raw = re.sub(r"^tiptoi\s+", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"^Audiodatei\s+", "", raw, flags=re.IGNORECASE)
    raw = _squash(raw)
    if not raw:
        raw = file_name.removesuffix(".gme")
    return raw


def _category(value: str) -> str:
    value = _squash(value)
    value = value.replace("Audiodateien tiptoi®", "").replace("Audiodateien tiptoi", "")
    return _squash(value) or "Unbekannt"


def _category_from_source_url(source_url: str) -> str | None:
    path = unquote(urlparse(source_url).path)
    for segment in path.split("/"):
        if segment.startswith("Audiodateien_tiptoi"):
            segment = segment.replace("_", " ")
            return _category(segment)
    return None


def _series(name: str) -> str | None:
    lowered = name.casefold()
    if "wissen & quizzen" in lowered or "wissen und quizzen" in lowered:
        return "Wissen & Quizzen"
    if "quizzen & weetjes" in lowered:
        return "Quizzen & Weetjes"
    return None


def _special_rule(name: str, category: str) -> str | None:
    haystack = f"{name} {category}".casefold()
    if (
        "wissen & quizzen" in haystack
        or "wissen und quizzen" in haystack
        or "quizzen & weetjes" in haystack
    ):
        return "wissen_und_quizzen"
    return None


def _registration_required(name: str, category: str) -> bool:
    haystack = f"{name} {category}".casefold()
    return "registrierung" in haystack or "login" in haystack or "konto" in haystack


def _squash(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _looks_like_audio_detail_link(path: str, text: str) -> bool:
    lower_path = path.casefold()
    lower_text = text.casefold()
    last_segment = lower_path.rsplit("/", maxsplit=1)[-1]
    if lower_path.endswith(".gme") or lower_path.endswith(".pdf"):
        return False
    if "audiodateien_tiptoi" not in lower_path:
        return False
    if "tiptoi" not in lower_path:
        return False
    if "audiodatei_" in last_segment or "audioatei_" in last_segment:
        return True
    return "audiodatei" in lower_text or "audioatei" in lower_text
