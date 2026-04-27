"""Business rules for special tiptoi content."""

from __future__ import annotations

import unicodedata

from .models import Dependency, DependencyType, Title

WISSEN_QUIZZEN_LINK_FILE = "WissenManage.gme"
WISSEN_QUIZZEN_LINK_URL = "https://cdn.ravensburger.de/db/applications/WissenManage.gme"
WISSEN_QUIZZEN_SOURCE_URL = (
    "https://service.ravensburger.de/tiptoi%C2%AE/Produkte_FAQs/Wissen_und_Quizzen_von_tiptoi"
)


def _normalize(value: str | None) -> str:
    if not value:
        return ""
    normalized = unicodedata.normalize("NFKD", value).casefold()
    return "".join(character for character in normalized if not unicodedata.combining(character))


class RulesEngine:
    """Central place for special content handling."""

    def dependencies_for(self, title: Title) -> tuple[Dependency, ...]:
        if self.is_wissen_und_quizzen(title):
            return (
                Dependency(
                    origin_title_id=title.id,
                    required_file_name=WISSEN_QUIZZEN_LINK_FILE,
                    dependency_type=DependencyType.LINK_FILE,
                    description=(
                        "Wissen & Quizzen benötigt zusätzlich die Verknüpfungsdatei "
                        f"{WISSEN_QUIZZEN_LINK_FILE}."
                    ),
                ),
            )
        return ()

    def is_wissen_und_quizzen(self, title: Title) -> bool:
        haystack = " ".join(
            _normalize(part)
            for part in (title.name, title.category, title.series, title.special_rule)
            if part
        )
        indicators = (
            "wissen & quizzen",
            "wissen und quizzen",
            "quizzen & wissen",
            "quizzen und wissen",
            "quizzen & weetjes",
            "quizzen und weetjes",
        )
        return any(indicator in haystack for indicator in indicators)

    def content_warnings(self, title: Title) -> tuple[str, ...]:
        warnings: list[str] = []
        if self.is_wissen_und_quizzen(title):
            warnings.append(
                "Für Wissen & Quizzen muss zusätzlich WissenManage.gme auf dem Stift liegen."
            )
        if title.registration_required:
            warnings.append(
                "Dieser Titel ist als registrierungspflichtig markiert und im MVP nur eingeschränkt unterstützt."
            )
        if title.special_rule and not self.is_wissen_und_quizzen(title):
            warnings.append(f"Sonderregel: {title.special_rule}")
        return tuple(warnings)

    def known_dependency_title(self, file_name: str) -> Title | None:
        if file_name.casefold() != WISSEN_QUIZZEN_LINK_FILE.casefold():
            return None
        return Title(
            name="WissenManage",
            category="System",
            file_name=WISSEN_QUIZZEN_LINK_FILE,
            download_url=WISSEN_QUIZZEN_LINK_URL,
            source_url=WISSEN_QUIZZEN_SOURCE_URL,
            special_rule="Verknüpfungsdatei",
        )
