"""Device inventory, comparison and safe synchronization."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from .errors import DeviceError, FileSystemError
from .models import DeviceFile, Download, DownloadStatus, SyncAction, SyncOperation, SyncPlan, Title
from .rules_engine import RulesEngine

LOGGER = logging.getLogger(__name__)


class SyncRepository(Protocol):
    def list_downloads(self) -> list[Download]: ...

    def list_titles(self, search: str | None = None, category: str | None = None) -> list[Title]: ...

    def get_title_by_file_name(self, file_name: str) -> Title | None: ...


@dataclass(frozen=True)
class TargetValidation:
    writable: bool
    free_bytes: int
    required_bytes: int
    message: str = ""


class SyncService:
    def __init__(self, repository: SyncRepository, rules_engine: RulesEngine | None = None) -> None:
        self.repository = repository
        self.rules_engine = rules_engine or RulesEngine()

    def inventory_device(self, device_path: Path) -> list[DeviceFile]:
        self._ensure_device_path(device_path)
        files: list[DeviceFile] = []
        for path in sorted(device_path.glob("*.gme"), key=lambda item: item.name.casefold()):
            if not path.is_file():
                continue
            stat = path.stat()
            title = self.repository.get_title_by_file_name(path.name)
            files.append(
                DeviceFile(
                    file_name=path.name,
                    file_size=stat.st_size,
                    modified_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
                    title_id=title.id if title else None,
                )
            )
        return files

    def build_plan(
        self,
        device_path: Path,
        *,
        selected_title_ids: Iterable[int] | None = None,
        include_all_downloads: bool = True,
    ) -> SyncPlan:
        self._ensure_device_path(device_path)
        device_files = self.inventory_device(device_path)
        device_by_name = {file.file_name.casefold(): file for file in device_files}
        all_downloads = self._completed_downloads()
        downloads = all_downloads

        selected_ids = set(selected_title_ids or ())
        if selected_ids:
            downloads = [download for download in downloads if download.title_id in selected_ids]
        elif not include_all_downloads:
            downloads = []

        titles_by_id = {title.id: title for title in self.repository.list_titles() if title.id is not None}
        operations: list[SyncOperation] = []

        for download in downloads:
            title = titles_by_id.get(download.title_id)
            file_name = Path(download.local_path).name
            target_path = device_path / file_name
            device_file = device_by_name.get(file_name.casefold())
            if device_file is None:
                operations.append(
                    SyncOperation(
                        action=SyncAction.INSTALL,
                        title_id=download.title_id,
                        file_name=file_name,
                        source_path=download.local_path,
                        target_path=target_path,
                        bytes_required=download.file_size,
                        message="Fehlt auf dem Stift und kann installiert werden.",
                    )
                )
            elif device_file.file_size != download.file_size:
                operations.append(
                    SyncOperation(
                        action=SyncAction.REPLACE,
                        title_id=download.title_id,
                        file_name=file_name,
                        source_path=download.local_path,
                        target_path=target_path,
                        bytes_required=download.file_size,
                        message="Die lokale Datei unterscheidet sich von der Datei auf dem Stift.",
                        requires_confirmation=True,
                    )
                )
            else:
                operations.append(
                    SyncOperation(
                        action=SyncAction.KEEP,
                        title_id=download.title_id,
                        file_name=file_name,
                        source_path=download.local_path,
                        target_path=target_path,
                        message="Bereits aktuell auf dem Stift.",
                    )
                )

            if title is not None:
                operations.extend(
                    self._dependency_operations(title, device_by_name, all_downloads, device_path)
                )

        known_file_names = {download.local_path.name.casefold() for download in self._completed_downloads()}
        known_catalog_names = {
            title.file_name.casefold()
            for title in self.repository.list_titles()
            if title.file_name
        }
        unknown = tuple(
            file
            for file in device_files
            if file.file_name.casefold() not in known_file_names
            and file.file_name.casefold() not in known_catalog_names
        )

        return SyncPlan(operations=tuple(self._dedupe_operations(operations)), unknown_device_files=unknown)

    def validate_target(self, device_path: Path, plan: SyncPlan) -> TargetValidation:
        self._ensure_device_path(device_path)
        write_probe = device_path / ".tiptoi-manager-write-test"
        try:
            write_probe.write_text("ok", encoding="utf-8")
            write_probe.unlink(missing_ok=True)
        except OSError as exc:
            return TargetValidation(
                writable=False,
                free_bytes=0,
                required_bytes=plan.copy_bytes_required,
                message=f"Das Ziel ist nicht beschreibbar: {exc}",
            )

        usage = shutil.disk_usage(device_path)
        if usage.free < plan.copy_bytes_required:
            return TargetValidation(
                writable=True,
                free_bytes=usage.free,
                required_bytes=plan.copy_bytes_required,
                message="Auf dem Stift ist nicht genug freier Speicher vorhanden.",
            )
        return TargetValidation(
            writable=True,
            free_bytes=usage.free,
            required_bytes=plan.copy_bytes_required,
            message="Ziel ist beschreibbar und es ist genug Speicher frei.",
        )

    def execute_plan(
        self,
        device_path: Path,
        plan: SyncPlan,
        *,
        allow_replace: bool = False,
        allow_remove: bool = False,
    ) -> list[SyncOperation]:
        validation = self.validate_target(device_path, plan)
        if not validation.writable:
            raise DeviceError(validation.message)
        if validation.free_bytes < validation.required_bytes:
            raise DeviceError(validation.message)

        executed: list[SyncOperation] = []
        for operation in plan.operations:
            if operation.action == SyncAction.INSTALL:
                self._copy(operation)
                executed.append(operation)
            elif operation.action == SyncAction.REPLACE:
                if not allow_replace:
                    continue
                self._copy(operation)
                executed.append(operation)
            elif operation.action == SyncAction.REMOVE:
                if not allow_remove:
                    continue
                self._remove(operation)
                executed.append(operation)
        LOGGER.info("executed %s sync operations", len(executed))
        return executed

    def build_remove_plan(self, device_path: Path, file_names: Iterable[str]) -> SyncPlan:
        self._ensure_device_path(device_path)
        operations: list[SyncOperation] = []
        for file_name in file_names:
            safe_name = self._safe_gme_name(file_name)
            target = device_path / safe_name
            if not target.exists():
                continue
            operations.append(
                SyncOperation(
                    action=SyncAction.REMOVE,
                    file_name=safe_name,
                    target_path=target,
                    message="Wird nach Bestätigung vom Stift gelöscht.",
                    requires_confirmation=True,
                )
            )
        return SyncPlan(operations=tuple(operations))

    def _completed_downloads(self) -> list[Download]:
        return [
            download
            for download in self.repository.list_downloads()
            if download.status == DownloadStatus.COMPLETED and download.local_path.exists()
        ]

    def _dependency_operations(
        self,
        title: Title,
        device_by_name: dict[str, DeviceFile],
        downloads: list[Download],
        device_path: Path,
    ) -> list[SyncOperation]:
        downloads_by_name = {download.local_path.name.casefold(): download for download in downloads}
        operations: list[SyncOperation] = []
        for dependency in self.rules_engine.dependencies_for(title):
            required = dependency.required_file_name
            required_key = required.casefold()
            device_file = device_by_name.get(required_key)
            download = downloads_by_name.get(required_key)
            if download is None:
                if device_file is None:
                    operations.append(
                        SyncOperation(
                            action=SyncAction.WARNING,
                            title_id=title.id,
                            file_name=required,
                            message=dependency.description + " Die Datei ist lokal noch nicht vorhanden.",
                            requires_confirmation=True,
                        )
                    )
                continue

            target_path = device_path / required
            if device_file is None:
                operations.append(
                    SyncOperation(
                        action=SyncAction.INSTALL,
                        title_id=download.title_id,
                        file_name=required,
                        source_path=download.local_path,
                        target_path=target_path,
                        bytes_required=download.file_size,
                        message=dependency.description + " Wird automatisch mitinstalliert.",
                    )
                )
            elif device_file.file_size != download.file_size:
                operations.append(
                    SyncOperation(
                        action=SyncAction.REPLACE,
                        title_id=download.title_id,
                        file_name=required,
                        source_path=download.local_path,
                        target_path=target_path,
                        bytes_required=download.file_size,
                        message=dependency.description + " Die lokale Zusatzdatei unterscheidet sich vom Stift.",
                        requires_confirmation=True,
                    )
                )
        return operations

    def _dedupe_operations(self, operations: Iterable[SyncOperation]) -> list[SyncOperation]:
        seen: set[tuple[SyncAction, str, int | None]] = set()
        unique: list[SyncOperation] = []
        for operation in operations:
            key = (operation.action, operation.file_name.casefold(), operation.title_id)
            if key in seen:
                continue
            seen.add(key)
            unique.append(operation)
        return unique

    def _copy(self, operation: SyncOperation) -> None:
        if operation.source_path is None or operation.target_path is None:
            raise FileSystemError("Der Kopiervorgang ist unvollständig geplant.")
        self._safe_gme_name(operation.target_path.name)
        operation.target_path.parent.mkdir(parents=True, exist_ok=True)
        temp_target = operation.target_path.with_suffix(operation.target_path.suffix + ".part")
        try:
            shutil.copy2(operation.source_path, temp_target)
            os.replace(temp_target, operation.target_path)
            LOGGER.info("copied %s to %s", operation.source_path, operation.target_path)
        except OSError as exc:
            raise FileSystemError("Die Datei konnte nicht auf den Stift kopiert werden.", detail=str(exc)) from exc
        finally:
            temp_target.unlink(missing_ok=True)

    def _remove(self, operation: SyncOperation) -> None:
        if operation.target_path is None:
            raise FileSystemError("Der Löschvorgang ist unvollständig geplant.")
        self._safe_gme_name(operation.target_path.name)
        try:
            operation.target_path.unlink(missing_ok=True)
            LOGGER.info("removed %s", operation.target_path)
        except OSError as exc:
            raise FileSystemError("Die Datei konnte nicht vom Stift gelöscht werden.", detail=str(exc)) from exc

    def _ensure_device_path(self, device_path: Path) -> None:
        if not device_path.exists() or not device_path.is_dir():
            raise DeviceError("Das ausgewählte Ziel ist kein vorhandener Ordner oder Laufwerkspfad.")

    def _safe_gme_name(self, file_name: str) -> str:
        safe_name = Path(file_name).name
        if safe_name != file_name or not safe_name.lower().endswith(".gme"):
            raise FileSystemError("Aus Sicherheitsgründen werden nur .gme-Dateien im Zielordner verwaltet.")
        return safe_name
