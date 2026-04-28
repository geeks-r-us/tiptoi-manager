"""SQLite persistence for catalog, library and device metadata."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from tiptoi_manager.core.models import (
    Dependency,
    DependencyType,
    Device,
    DeviceFile,
    Download,
    DownloadStatus,
    Title,
)


class SQLiteRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def upsert_title(self, title: Title) -> Title:
        with self._connect() as connection:
            existing = None
            if title.external_key:
                existing = connection.execute(
                    "SELECT id FROM titles WHERE external_key = ?",
                    (title.external_key,),
                ).fetchone()
            if existing is None:
                existing = connection.execute(
                    "SELECT id FROM titles WHERE lower(file_name) = lower(?)",
                    (title.file_name,),
                ).fetchone()

            if existing:
                title_id = int(existing["id"])
                connection.execute(
                    """
                    UPDATE titles
                    SET external_key = ?, name = ?, category = ?, series = ?, language = ?,
                        image_url = ?, file_name = ?, download_url = ?, source_url = ?,
                        special_rule = ?, registration_required = ?, last_seen_at = ?
                    WHERE id = ?
                    """,
                    self._title_values(title) + (title_id,),
                )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO titles (
                        external_key, name, category, series, language, image_url, file_name,
                        download_url, source_url, special_rule, registration_required, last_seen_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    self._title_values(title),
                )
                title_id = int(cursor.lastrowid)
            return title.with_id(title_id)

    def list_titles(self, search: str | None = None, category: str | None = None) -> list[Title]:
        query = "SELECT * FROM titles"
        clauses: list[str] = []
        params: list[Any] = []
        if search:
            clauses.append("(lower(name) LIKE lower(?) OR lower(file_name) LIKE lower(?))")
            params.extend([f"%{search}%", f"%{search}%"])
        if category:
            clauses.append("category = ?")
            params.append(category)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY name COLLATE NOCASE"
        with self._connect() as connection:
            return [self._row_to_title(row) for row in connection.execute(query, params).fetchall()]

    def get_title(self, title_id: int) -> Title | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM titles WHERE id = ?", (title_id,)).fetchone()
        return self._row_to_title(row) if row else None

    def get_title_by_file_name(self, file_name: str) -> Title | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM titles WHERE lower(file_name) = lower(?)",
                (file_name,),
            ).fetchone()
        return self._row_to_title(row) if row else None

    def record_download(self, download: Download) -> Download:
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT id FROM downloads WHERE title_id = ?",
                (download.title_id,),
            ).fetchone()
            if existing:
                download_id = int(existing["id"])
                connection.execute(
                    """
                    UPDATE downloads
                    SET local_path = ?, file_size = ?, sha256 = ?, downloaded_at = ?,
                        status = ?, error_message = ?
                    WHERE id = ?
                    """,
                    self._download_values(download) + (download_id,),
                )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO downloads (
                        title_id, local_path, file_size, sha256, downloaded_at, status, error_message
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (download.title_id,) + self._download_values(download),
                )
                download_id = int(cursor.lastrowid)
            return Download(
                id=download_id,
                title_id=download.title_id,
                local_path=download.local_path,
                file_size=download.file_size,
                sha256=download.sha256,
                downloaded_at=download.downloaded_at,
                status=download.status,
                error_message=download.error_message,
            )

    def get_download_by_title_id(self, title_id: int) -> Download | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM downloads WHERE title_id = ?",
                (title_id,),
            ).fetchone()
        return self._row_to_download(row) if row else None

    def list_downloads(self) -> list[Download]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM downloads ORDER BY downloaded_at DESC, id DESC"
            ).fetchall()
        return [self._row_to_download(row) for row in rows]

    def upsert_device(self, device: Device) -> Device:
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT id FROM devices WHERE mount_path = ?",
                (str(device.mount_path),),
            ).fetchone()
            if existing:
                device_id = int(existing["id"])
                connection.execute(
                    """
                    UPDATE devices
                    SET platform = ?, label = ?, last_seen_at = ?
                    WHERE id = ?
                    """,
                    (
                        device.platform,
                        device.label,
                        _format_datetime(device.last_seen_at),
                        device_id,
                    ),
                )
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO devices (platform, mount_path, label, last_seen_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        device.platform,
                        str(device.mount_path),
                        device.label,
                        _format_datetime(device.last_seen_at),
                    ),
                )
                device_id = int(cursor.lastrowid)
            return Device(
                id=device_id,
                platform=device.platform,
                mount_path=device.mount_path,
                label=device.label,
                last_seen_at=device.last_seen_at,
            )

    def list_devices(self) -> list[Device]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM devices ORDER BY last_seen_at DESC"
            ).fetchall()
        return [self._row_to_device(row) for row in rows]

    def replace_device_files(self, device_id: int, files: Iterable[DeviceFile]) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM device_files WHERE device_id = ?", (device_id,))
            connection.executemany(
                """
                INSERT INTO device_files (device_id, file_name, file_size, modified_at, title_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    (
                        device_id,
                        file.file_name,
                        file.file_size,
                        _format_datetime(file.modified_at),
                        file.title_id,
                    )
                    for file in files
                ),
            )

    def list_device_files(self, device_id: int) -> list[DeviceFile]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM device_files WHERE device_id = ? ORDER BY file_name COLLATE NOCASE",
                (device_id,),
            ).fetchall()
        return [self._row_to_device_file(row) for row in rows]

    def replace_dependencies(self, dependencies: Iterable[Dependency]) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM dependencies")
            connection.executemany(
                """
                INSERT INTO dependencies (
                    origin_title_id, required_title_id, required_file_name, dependency_type, description
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    (
                        dependency.origin_title_id,
                        dependency.required_title_id,
                        dependency.required_file_name,
                        dependency.dependency_type.value,
                        dependency.description,
                    )
                    for dependency in dependencies
                ),
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS titles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    external_key TEXT UNIQUE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    series TEXT,
                    language TEXT NOT NULL,
                    image_url TEXT,
                    file_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    download_url TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    special_rule TEXT,
                    registration_required INTEGER NOT NULL DEFAULT 0,
                    last_seen_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS downloads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title_id INTEGER NOT NULL UNIQUE,
                    local_path TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    sha256 TEXT,
                    downloaded_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    FOREIGN KEY (title_id) REFERENCES titles(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    mount_path TEXT NOT NULL UNIQUE,
                    label TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS device_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id INTEGER NOT NULL,
                    file_name TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    modified_at TEXT NOT NULL,
                    title_id INTEGER,
                    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE,
                    FOREIGN KEY (title_id) REFERENCES titles(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS dependencies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    origin_title_id INTEGER,
                    required_title_id INTEGER,
                    required_file_name TEXT NOT NULL,
                    dependency_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    FOREIGN KEY (origin_title_id) REFERENCES titles(id) ON DELETE CASCADE,
                    FOREIGN KEY (required_title_id) REFERENCES titles(id) ON DELETE SET NULL
                );
                """
            )
            self._ensure_column(connection, "titles", "image_url", "TEXT")

    def _title_values(self, title: Title) -> tuple[Any, ...]:
        return (
            title.external_key,
            title.name,
            title.category,
            title.series,
            title.language,
            title.image_url,
            title.file_name,
            title.download_url,
            title.source_url,
            title.special_rule,
            1 if title.registration_required else 0,
            _format_datetime(title.last_seen_at),
        )

    def _download_values(self, download: Download) -> tuple[Any, ...]:
        return (
            str(download.local_path),
            download.file_size,
            download.sha256,
            _format_datetime(download.downloaded_at),
            download.status.value,
            download.error_message,
        )

    def _row_to_title(self, row: sqlite3.Row) -> Title:
        return Title(
            id=int(row["id"]),
            external_key=row["external_key"],
            name=row["name"],
            category=row["category"],
            series=row["series"],
            language=row["language"],
            image_url=row["image_url"],
            file_name=row["file_name"],
            download_url=row["download_url"],
            source_url=row["source_url"],
            special_rule=row["special_rule"],
            registration_required=bool(row["registration_required"]),
            last_seen_at=_parse_datetime(row["last_seen_at"]),
        )

    def _ensure_column(
        self,
        connection: sqlite3.Connection,
        table_name: str,
        column_name: str,
        definition: str,
    ) -> None:
        columns = {
            row["name"]
            for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
        }
        if column_name not in columns:
            connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")

    def _row_to_download(self, row: sqlite3.Row) -> Download:
        return Download(
            id=int(row["id"]),
            title_id=int(row["title_id"]),
            local_path=Path(row["local_path"]),
            file_size=int(row["file_size"]),
            sha256=row["sha256"],
            downloaded_at=_parse_datetime(row["downloaded_at"]),
            status=DownloadStatus(row["status"]),
            error_message=row["error_message"],
        )

    def _row_to_device(self, row: sqlite3.Row) -> Device:
        return Device(
            id=int(row["id"]),
            platform=row["platform"],
            mount_path=Path(row["mount_path"]),
            label=row["label"],
            last_seen_at=_parse_datetime(row["last_seen_at"]),
        )

    def _row_to_device_file(self, row: sqlite3.Row) -> DeviceFile:
        return DeviceFile(
            id=int(row["id"]),
            device_id=int(row["device_id"]),
            file_name=row["file_name"],
            file_size=int(row["file_size"]),
            modified_at=_parse_datetime(row["modified_at"]),
            title_id=int(row["title_id"]) if row["title_id"] is not None else None,
        )


def _format_datetime(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed
