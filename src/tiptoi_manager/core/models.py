"""Shared domain models.

The project intentionally keeps the core models independent from Qt and
platform-specific APIs so the business logic can be tested without a GUI.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Self


def now_utc() -> datetime:
    return datetime.now(tz=UTC)


class DownloadStatus(str, Enum):
    MISSING = "missing"
    DOWNLOADING = "downloading"
    COMPLETED = "completed"
    FAILED = "failed"


class SyncAction(str, Enum):
    INSTALL = "install"
    REPLACE = "replace"
    REMOVE = "remove"
    KEEP = "keep"
    WARNING = "warning"


class DependencyType(str, Enum):
    LINK_FILE = "link_file"
    AUDIO_FILE = "audio_file"
    SYSTEM_FILE = "system_file"


@dataclass(frozen=True)
class Title:
    name: str
    category: str
    file_name: str
    download_url: str
    source_url: str
    id: int | None = None
    external_key: str | None = None
    series: str | None = None
    language: str = "de"
    image_url: str | None = None
    special_rule: str | None = None
    registration_required: bool = False
    last_seen_at: datetime = field(default_factory=now_utc)

    @property
    def normalized_file_name(self) -> str:
        return self.file_name.strip()

    def with_id(self, title_id: int) -> Self:
        return Title(
            id=title_id,
            external_key=self.external_key,
            name=self.name,
            category=self.category,
            series=self.series,
            language=self.language,
            image_url=self.image_url,
            file_name=self.file_name,
            download_url=self.download_url,
            source_url=self.source_url,
            special_rule=self.special_rule,
            registration_required=self.registration_required,
            last_seen_at=self.last_seen_at,
        )


@dataclass(frozen=True)
class Download:
    title_id: int
    local_path: Path
    file_size: int
    sha256: str | None
    downloaded_at: datetime
    status: DownloadStatus
    id: int | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class Device:
    platform: str
    mount_path: Path
    label: str
    last_seen_at: datetime = field(default_factory=now_utc)
    id: int | None = None


@dataclass(frozen=True)
class DeviceFile:
    file_name: str
    file_size: int
    modified_at: datetime
    device_id: int | None = None
    title_id: int | None = None
    id: int | None = None


@dataclass(frozen=True)
class Dependency:
    origin_title_id: int | None
    required_file_name: str
    dependency_type: DependencyType
    description: str
    required_title_id: int | None = None


@dataclass(frozen=True)
class DeviceCandidate:
    path: Path
    label: str
    writable: bool
    confidence: int
    reason: str


@dataclass(frozen=True)
class SyncOperation:
    action: SyncAction
    file_name: str
    title_id: int | None = None
    source_path: Path | None = None
    target_path: Path | None = None
    bytes_required: int = 0
    message: str = ""
    requires_confirmation: bool = False


@dataclass(frozen=True)
class SyncPlan:
    operations: tuple[SyncOperation, ...]
    unknown_device_files: tuple[DeviceFile, ...] = ()

    @property
    def copy_bytes_required(self) -> int:
        return sum(
            operation.bytes_required
            for operation in self.operations
            if operation.action in {SyncAction.INSTALL, SyncAction.REPLACE}
        )

    @property
    def blocking_warnings(self) -> tuple[SyncOperation, ...]:
        return tuple(
            operation
            for operation in self.operations
            if operation.action == SyncAction.WARNING and operation.requires_confirmation
        )
