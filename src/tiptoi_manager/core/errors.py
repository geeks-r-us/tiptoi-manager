"""Domain-specific exceptions with user-facing messages."""

from __future__ import annotations


class TiptoiManagerError(Exception):
    """Base class for controlled application errors."""

    user_message = "Die Aktion konnte nicht abgeschlossen werden."

    def __init__(self, message: str | None = None, *, detail: str | None = None) -> None:
        super().__init__(message or self.user_message)
        self.detail = detail


class CatalogError(TiptoiManagerError):
    user_message = "Der Katalog konnte nicht aktualisiert werden."


class DownloadError(TiptoiManagerError):
    user_message = "Die Audiodatei konnte nicht heruntergeladen werden."


class DeviceError(TiptoiManagerError):
    user_message = "Der tiptoi-Stift konnte nicht verwendet werden."


class FileSystemError(TiptoiManagerError):
    user_message = "Die Dateioperation konnte nicht durchgeführt werden."


class IntegrityError(TiptoiManagerError):
    user_message = "Die geprüften Dateien passen nicht zum erwarteten Zustand."


class UnsupportedContentError(TiptoiManagerError):
    user_message = "Dieser Inhalt wird im MVP nur eingeschränkt unterstützt."

