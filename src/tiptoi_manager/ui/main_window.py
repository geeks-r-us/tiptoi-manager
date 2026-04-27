"""PySide6 main window for the tiptoi Manager MVP."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QSize, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QProgressBar,
    QStackedWidget,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from tiptoi_manager.app import ApplicationServices
from tiptoi_manager.core.errors import TiptoiManagerError
from tiptoi_manager.core.models import DeviceCandidate, DownloadStatus, SyncAction, SyncPlan, Title


class _Worker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, function: Callable[[], Any]) -> None:
        super().__init__()
        self.function = function

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(self.function())
        except TiptoiManagerError as exc:
            message = str(exc)
            if exc.detail:
                message = f"{message}\n\nDetails: {exc.detail}"
            self.failed.emit(message)
        except Exception as exc:  # pragma: no cover - GUI safety net
            self.failed.emit(f"Unerwarteter Fehler: {exc}")


class _TaskController(QObject):
    def __init__(
        self,
        window: "MainWindow",
        thread: QThread,
        worker: _Worker,
        on_success: Callable[[Any], None],
        show_progress: bool,
    ) -> None:
        super().__init__(window)
        self.window = window
        self.thread = thread
        self.worker = worker
        self.on_success = on_success
        self.show_progress = show_progress

    @Slot(object)
    def handle_finished(self, result: Any) -> None:
        self.window._background_success(self, result)

    @Slot(str)
    def handle_failed(self, message: str) -> None:
        self.window._background_failed(self, message)


class MainWindow(QMainWindow):
    def __init__(self, services: ApplicationServices) -> None:
        super().__init__()
        self.services = services
        self.current_device_path: Path | None = None
        self.current_plan: SyncPlan | None = None
        self._threads: list[QThread] = []
        self._task_controllers: list[_TaskController] = []
        self._image_task_running = False
        self._pending_image_items: dict[int, str] = {}
        self._device_poll_running = False
        self._auto_inventoried_device_path: Path | None = None

        self.setWindowTitle("tiptoi Manager")
        self.status_label = QLabel("Bereit")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.progress.setMaximumWidth(180)
        self.device_storage_label = QLabel("Stift: kein Speicher")
        self.device_storage_label.setMinimumWidth(260)
        self.device_storage_progress = QProgressBar()
        self.device_storage_progress.setRange(0, 100)
        self.device_storage_progress.setValue(0)
        self.device_storage_progress.setMaximumWidth(160)
        self.statusBar().addPermanentWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.progress)
        self.statusBar().addPermanentWidget(self.device_storage_label)
        self.statusBar().addPermanentWidget(self.device_storage_progress)
        self._build_menu()

        tabs = QTabWidget()
        tabs.addTab(self._build_catalog_tab(), "Katalog")
        tabs.addTab(self._build_settings_tab(), "Einstellungen")
        self.setCentralWidget(tabs)

        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._finish_all_tasks)

        self._reload_all_views()
        self._start_device_auto_detection()

    def _build_menu(self) -> None:
        quit_action = QAction("Beenden", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu = self.menuBar().addMenu("Datei")
        file_menu.addAction(quit_action)

    def closeEvent(self, event: Any) -> None:
        self._finish_all_tasks()
        super().closeEvent(event)

    def _start_device_auto_detection(self) -> None:
        self.device_poll_timer = QTimer(self)
        self.device_poll_timer.setInterval(5000)
        self.device_poll_timer.timeout.connect(self._poll_devices)
        self.device_poll_timer.start()
        QTimer.singleShot(0, self._poll_devices)

    def _build_catalog_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        filters = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Titel oder Dateiname suchen")
        self.search_input.textChanged.connect(self.reload_catalog_table)
        self.category_filter = QComboBox()
        self.category_filter.currentTextChanged.connect(self.reload_catalog_table)
        self.download_filter = QComboBox()
        self.download_filter.addItem("Alle Downloads", "all")
        self.download_filter.addItem("Nur lokal", "local")
        self.download_filter.addItem("Nur fehlend", "missing")
        self.download_filter.currentIndexChanged.connect(self.reload_catalog_table)
        self.device_status_filter = QComboBox()
        self.device_status_filter.addItem("Alle Stiftstatus", "all")
        self.device_status_filter.addItem("Nur installiert", "installed")
        self.device_status_filter.addItem("Nur fehlend", "missing")
        self.device_status_filter.currentIndexChanged.connect(self.reload_catalog_table)
        self.catalog_view_selector = QComboBox()
        self.catalog_view_selector.addItem("Liste")
        self.catalog_view_selector.addItem("Kacheln")
        self.catalog_view_selector.currentIndexChanged.connect(self._catalog_view_changed)
        filters.addWidget(QLabel("Suche"))
        filters.addWidget(self.search_input, 1)
        filters.addWidget(QLabel("Kategorie"))
        filters.addWidget(self.category_filter)
        filters.addWidget(QLabel("Download"))
        filters.addWidget(self.download_filter)
        filters.addWidget(QLabel("Stiftstatus"))
        filters.addWidget(self.device_status_filter)
        filters.addWidget(QLabel("Ansicht"))
        filters.addWidget(self.catalog_view_selector)
        layout.addLayout(filters)

        device_bar = QHBoxLayout()
        self.device_path_input = QLineEdit()
        self.device_path_input.setPlaceholderText("Stift-Laufwerk oder Ordner auswählen")
        browse_button = QPushButton("Stift auswählen")
        browse_button.clicked.connect(self.choose_device_path)
        detect_button = QPushButton("Automatisch suchen")
        detect_button.clicked.connect(self.discover_devices)
        inventory_button = QPushButton("Stiftstatus prüfen")
        inventory_button.clicked.connect(self.reload_device_inventory)
        import_button = QPushButton("Auswahl vom Stift speichern")
        import_button.clicked.connect(self.import_selected_titles_from_device)
        plan_button = QPushButton("Sync-Vorschlag")
        plan_button.clicked.connect(self.build_sync_plan)
        execute_button = QPushButton("Vorschlag ausführen")
        execute_button.clicked.connect(self.execute_sync_plan)
        remove_button = QPushButton("Auswahl vom Stift löschen")
        remove_button.clicked.connect(self.remove_selected_device_files)
        device_bar.addWidget(QLabel("Stift"))
        device_bar.addWidget(self.device_path_input, 1)
        device_bar.addWidget(browse_button)
        device_bar.addWidget(detect_button)
        device_bar.addWidget(inventory_button)
        device_bar.addWidget(import_button)
        device_bar.addWidget(plan_button)
        device_bar.addWidget(execute_button)
        device_bar.addWidget(remove_button)
        layout.addLayout(device_bar)

        self.device_candidates = QComboBox()
        self.device_candidates.currentIndexChanged.connect(self._device_candidate_selected)
        layout.addWidget(self.device_candidates)

        self.catalog_table = QTableWidget(0, 7)
        self.catalog_table.setHorizontalHeaderLabels(
            ["Bild", "Titel", "Kategorie", "Datei", "Download", "Stift", "Hinweis"]
        )
        self.catalog_table.setIconSize(QSize(64, 64))
        self.catalog_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.catalog_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.catalog_table.itemSelectionChanged.connect(self.show_selected_title_details)
        self.catalog_table.horizontalHeader().setStretchLastSection(True)
        self.catalog_table.setSortingEnabled(True)

        self.catalog_tiles = QListWidget()
        self.catalog_tiles.setViewMode(QListWidget.ViewMode.IconMode)
        self.catalog_tiles.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.catalog_tiles.setMovement(QListWidget.Movement.Static)
        self.catalog_tiles.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.catalog_tiles.setIconSize(QSize(128, 128))
        self.catalog_tiles.setGridSize(QSize(190, 220))
        self.catalog_tiles.setSpacing(8)
        self.catalog_tiles.itemSelectionChanged.connect(self.show_selected_title_details)

        self.catalog_views = QStackedWidget()
        self.catalog_views.addWidget(self.catalog_table)
        self.catalog_views.addWidget(self.catalog_tiles)
        layout.addWidget(self.catalog_views, 1)

        self.detail_text = QPlainTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMaximumHeight(160)
        layout.addWidget(self.detail_text)

        actions = QHBoxLayout()
        refresh_button = QPushButton("Katalog aktualisieren")
        refresh_button.clicked.connect(self.refresh_catalog)
        download_button = QPushButton("Auswahl herunterladen")
        download_button.clicked.connect(self.download_selected_titles)
        install_button = QPushButton("Auswahl installieren")
        install_button.clicked.connect(self.install_selected_titles)
        actions.addWidget(refresh_button)
        actions.addWidget(download_button)
        actions.addWidget(install_button)
        actions.addStretch(1)
        layout.addLayout(actions)

        self.device_files_table = QTableWidget(0, 4)
        self.device_files_table.setHorizontalHeaderLabels(["Datei", "Größe", "Geändert", "Zuordnung"])
        self.device_files_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.device_files_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)

        self.plan_text = QPlainTextEdit()
        self.plan_text.setReadOnly(True)
        self.plan_text.setMaximumHeight(170)
        return widget

    def _build_library_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.library_table = QTableWidget(0, 5)
        self.library_table.setHorizontalHeaderLabels(
            ["Titel-ID", "Datei", "Größe", "Status", "Downloadzeitpunkt"]
        )
        self.library_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.library_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.library_table)

        refresh_button = QPushButton("Bibliothek neu laden")
        refresh_button.clicked.connect(self.reload_library_table)
        layout.addWidget(refresh_button, alignment=Qt.AlignmentFlag.AlignLeft)
        return widget

    def _build_device_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        selector = QHBoxLayout()
        self.device_path_input = QLineEdit()
        self.device_path_input.setPlaceholderText("Stift-Laufwerk oder Ordner auswählen")
        browse_button = QPushButton("Auswählen")
        browse_button.clicked.connect(self.choose_device_path)
        detect_button = QPushButton("Automatisch suchen")
        detect_button.clicked.connect(self.discover_devices)
        selector.addWidget(self.device_path_input, 1)
        selector.addWidget(browse_button)
        selector.addWidget(detect_button)
        layout.addLayout(selector)

        self.device_candidates = QComboBox()
        self.device_candidates.currentIndexChanged.connect(self._device_candidate_selected)
        layout.addWidget(self.device_candidates)

        self.device_files_table = QTableWidget(0, 4)
        self.device_files_table.setHorizontalHeaderLabels(["Datei", "Größe", "Geändert", "Zuordnung"])
        self.device_files_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.device_files_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.device_files_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.device_files_table, 1)

        self.plan_text = QPlainTextEdit()
        self.plan_text.setReadOnly(True)
        self.plan_text.setMaximumHeight(170)
        layout.addWidget(self.plan_text)

        actions = QHBoxLayout()
        inventory_button = QPushButton("Stiftinhalt lesen")
        inventory_button.clicked.connect(self.reload_device_inventory)
        plan_button = QPushButton("Sync-Vorschlag")
        plan_button.clicked.connect(self.build_sync_plan)
        execute_button = QPushButton("Vorschlag ausführen")
        execute_button.clicked.connect(self.execute_sync_plan)
        remove_button = QPushButton("Auswahl vom Stift löschen")
        remove_button.clicked.connect(self.remove_selected_device_files)
        actions.addWidget(inventory_button)
        actions.addWidget(plan_button)
        actions.addWidget(execute_button)
        actions.addWidget(remove_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        return widget

    def _build_settings_tab(self) -> QWidget:
        widget = QWidget()
        form = QFormLayout(widget)
        form.addRow("Datenverzeichnis", QLabel(str(self.services.paths.data_dir)))
        form.addRow("Downloadpfad", QLabel(str(self.services.paths.download_dir)))
        form.addRow("Datenbank", QLabel(str(self.services.paths.database_path)))
        form.addRow("Logdatei", QLabel(str(self.services.log_file)))
        if self.services.catalog_service.catalog_provider is not None:
            catalog_source = (
                f"{self.services.catalog_service.catalog_provider.source_name}/"
                f"{self.services.catalog_service.language}"
            )
        else:
            catalog_source = self.services.catalog_service.source_url
        form.addRow("Katalogquelle", QLabel(catalog_source))
        return widget

    def _reload_all_views(self) -> None:
        self.reload_category_filter()
        self.reload_catalog_table()
        self.update_device_storage_status()

    def update_device_storage_status(self) -> None:
        if self.current_device_path is None or not self.current_device_path.exists():
            self.device_storage_label.setText("Stift: kein Speicher")
            self.device_storage_progress.setValue(0)
            return
        try:
            usage = shutil.disk_usage(self.current_device_path)
        except OSError:
            self.device_storage_label.setText("Stift: Speicher nicht lesbar")
            self.device_storage_progress.setValue(0)
            return
        used = usage.total - usage.free
        percent = int(round((used / usage.total) * 100)) if usage.total else 0
        self.device_storage_label.setText(
            f"Stift: {_format_bytes(used)} von {_format_bytes(usage.total)} belegt, "
            f"{_format_bytes(usage.free)} frei"
        )
        self.device_storage_progress.setValue(max(0, min(100, percent)))

    def reload_category_filter(self) -> None:
        current = self.category_filter.currentText() if self.category_filter.count() else ""
        self.category_filter.blockSignals(True)
        self.category_filter.clear()
        self.category_filter.addItem("Alle Kategorien")
        for category in self.services.catalog_service.categories():
            self.category_filter.addItem(category)
        index = self.category_filter.findText(current)
        if index >= 0:
            self.category_filter.setCurrentIndex(index)
        self.category_filter.blockSignals(False)

    def reload_catalog_table(self) -> None:
        search = self.search_input.text().strip()
        category = self.category_filter.currentText()
        if category == "Alle Kategorien":
            category = None
        titles = self.services.catalog_service.list_titles(search=search or None, category=category)
        downloaded_ids = self.services.library_service.downloaded_title_ids()
        device_names = self._current_device_file_names()
        download_filter = self.download_filter.currentData()
        device_filter = self.device_status_filter.currentData()
        rows: list[tuple[Title, str, str]] = []
        for title in titles:
            is_downloaded = title.id in downloaded_ids
            is_installed = title.file_name.casefold() in device_names
            if download_filter == "local" and not is_downloaded:
                continue
            if download_filter == "missing" and is_downloaded:
                continue
            if device_filter == "installed" and not is_installed:
                continue
            if device_filter == "missing" and is_installed:
                continue
            rows.append(
                (
                    title,
                    "lokal" if is_downloaded else "fehlt",
                    "installiert" if is_installed else "fehlt",
                )
            )

        sort_column = self.catalog_table.horizontalHeader().sortIndicatorSection()
        sort_order = self.catalog_table.horizontalHeader().sortIndicatorOrder()
        self.catalog_table.setSortingEnabled(False)
        self.catalog_table.setRowCount(len(rows))
        self.catalog_tiles.blockSignals(True)
        self.catalog_tiles.clear()
        for row, (title, downloaded, installed) in enumerate(rows):
            self.catalog_table.setRowHeight(row, 74)
            self._set_image_item(self.catalog_table, row, 0, title)
            self._set_item(self.catalog_table, row, 1, title.name, title.id)
            self._set_item(self.catalog_table, row, 2, title.category, title.id)
            self._set_item(self.catalog_table, row, 3, title.file_name, title.id)
            warnings = "; ".join(self.services.rules_engine.content_warnings(title))
            self._set_item(self.catalog_table, row, 4, downloaded, title.id)
            self._set_item(self.catalog_table, row, 5, installed, title.id)
            self._set_item(self.catalog_table, row, 6, warnings, title.id)
            self._add_catalog_tile(title, downloaded=downloaded, installed=installed)
        self.catalog_tiles.blockSignals(False)
        self.catalog_table.resizeColumnsToContents()
        self.catalog_table.setColumnWidth(0, 82)
        self.catalog_table.setSortingEnabled(True)
        if sort_column >= 0:
            self.catalog_table.sortItems(sort_column, sort_order)
        self._queue_catalog_images([title for title, _, _ in rows])

    def _catalog_view_changed(self, index: int) -> None:
        self.catalog_views.setCurrentIndex(index)
        self.show_selected_title_details()

    def reload_library_table(self) -> None:
        downloads = self.services.library_service.list_downloads(existing_only=False)
        if not hasattr(self, "library_table"):
            return
        self.library_table.setRowCount(len(downloads))
        for row, download in enumerate(downloads):
            self._set_item(self.library_table, row, 0, str(download.title_id), download.title_id)
            self._set_item(self.library_table, row, 1, str(download.local_path), download.title_id)
            self._set_item(self.library_table, row, 2, _format_bytes(download.file_size), download.title_id)
            self._set_item(self.library_table, row, 3, download.status.value, download.title_id)
            self._set_item(
                self.library_table,
                row,
                4,
                download.downloaded_at.astimezone().strftime("%Y-%m-%d %H:%M"),
                download.title_id,
            )
        self.library_table.resizeColumnsToContents()

    def reload_device_inventory(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return

        def task() -> list[Any]:
            return self.services.sync_service.inventory_device(device_path)

        def success(files: list[Any]) -> None:
            self.current_device_path = device_path
            self._show_device_files(files)
            self.reload_catalog_table()
            self.update_device_storage_status()
            self._set_status(f"{len(files)} .gme-Dateien auf dem Stift gefunden")

        self._run_background("Stiftinhalt wird gelesen ...", task, success)

    def refresh_catalog(self) -> None:
        def task() -> Any:
            return self.services.catalog_service.refresh()

        def success(result: Any) -> None:
            self.reload_category_filter()
            self.reload_catalog_table()
            self._set_status(f"Katalog aktualisiert: {result.imported} importiert, {result.total} gesamt")

        self._run_background("Katalog wird aktualisiert ...", task, success)

    def discover_devices(self) -> None:
        def task() -> list[DeviceCandidate]:
            return self.services.device_locator.discover()

        def success(candidates: list[DeviceCandidate]) -> None:
            tiptoi_candidates = self._tiptoi_device_candidates(candidates)
            self._show_device_candidates(tiptoi_candidates)
            if tiptoi_candidates:
                self.device_candidates.setCurrentIndex(0)
                self._apply_device_candidate(tiptoi_candidates[0])
            self._set_status(f"{len(tiptoi_candidates)} tiptoi-Stifte gefunden")

        self._run_background("Geräte werden gesucht ...", task, success)

    def _poll_devices(self) -> None:
        if self._device_poll_running:
            return
        self._device_poll_running = True

        def task() -> list[DeviceCandidate]:
            try:
                return self.services.device_locator.discover()
            except Exception:
                return []

        def success(candidates: list[DeviceCandidate]) -> None:
            self._device_poll_running = False
            tiptoi_candidates = self._tiptoi_device_candidates(candidates)
            self._show_device_candidates(tiptoi_candidates)
            best = self._best_auto_device_candidate(tiptoi_candidates)
            if best is None:
                if self.current_device_path is not None and not self.current_device_path.exists():
                    self.current_device_path = None
                    self.device_path_input.clear()
                    self._auto_inventoried_device_path = None
                    self.update_device_storage_status()
                    self.reload_catalog_table()
                return
            current_missing = self.current_device_path is None or not self.current_device_path.exists()
            if current_missing:
                self._apply_device_candidate(best)
                self._set_status(f"Stift automatisch erkannt: {best.path}")
            if self.current_device_path == best.path and self._auto_inventoried_device_path != best.path:
                self._auto_inventoried_device_path = best.path
                self.reload_device_inventory()

        self._run_background("Geräte werden gesucht ...", task, success, show_progress=False)

    def _show_device_candidates(self, candidates: list[DeviceCandidate]) -> None:
        current_path = self.current_device_path
        self.device_candidates.blockSignals(True)
        self.device_candidates.clear()
        if not candidates:
            self.device_candidates.addItem("Kein tiptoi-Stift gefunden", None)
        selected_index = -1
        for index, candidate in enumerate(candidates):
            label = f"{candidate.label} - {candidate.path} ({candidate.reason})"
            self.device_candidates.addItem(label, candidate)
            if current_path == candidate.path:
                selected_index = index
        if selected_index >= 0:
            self.device_candidates.setCurrentIndex(selected_index)
        self.device_candidates.blockSignals(False)

    def _best_auto_device_candidate(
        self,
        candidates: list[DeviceCandidate],
    ) -> DeviceCandidate | None:
        usable = [candidate for candidate in candidates if candidate.writable]
        return usable[0] if usable else None

    def _tiptoi_device_candidates(
        self,
        candidates: list[DeviceCandidate],
    ) -> list[DeviceCandidate]:
        return [
            candidate
            for candidate in candidates
            if candidate.confidence >= 70
            or "tiptoi" in candidate.label.casefold()
            or "tiptoi" in candidate.reason.casefold()
            or "ravensburger" in candidate.label.casefold()
            or "ravensburger" in candidate.reason.casefold()
        ]

    def download_selected_titles(self) -> None:
        title_ids = self._selected_catalog_title_ids()
        if not title_ids:
            self._show_info("Bitte wähle mindestens einen Titel im Katalog aus.")
            return

        def task() -> int:
            count = 0
            for title_id in title_ids:
                title = self.services.catalog_service.get_title(title_id)
                if title is not None:
                    self.services.download_service.download_title(title)
                    count += 1
            return count

        def success(count: int) -> None:
            self.reload_catalog_table()
            self.reload_library_table()
            self._set_status(f"{count} Titel heruntergeladen")

        self._run_background("Download läuft ...", task, success)

    def install_selected_titles(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return
        title_ids = self._selected_catalog_title_ids()
        if not title_ids:
            self._show_info("Bitte wähle mindestens einen Titel im Katalog aus.")
            return
        self._build_and_execute_selected_plan(device_path, title_ids)

    def import_selected_titles_from_device(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return
        selected_ids = self._selected_catalog_title_ids()
        if not selected_ids:
            self._show_info("Bitte wähle mindestens einen auf dem Stift installierten Titel aus.")
            return
        device_names = self._current_device_file_names()
        titles: list[Title] = []
        for title_id in selected_ids:
            title = self.services.catalog_service.get_title(title_id)
            if title is None:
                continue
            if title.file_name.casefold() in device_names:
                titles.append(title)
        if not titles:
            self._show_info("Die Auswahl enthält keine Titel, die auf dem Stift erkannt wurden.")
            return

        def task() -> int:
            return len(self.services.library_service.import_titles_from_device(titles, device_path))

        def success(count: int) -> None:
            self.reload_catalog_table()
            self._set_status(f"{count} Titel vom Stift gespeichert")

        self._run_background("Titel werden vom Stift gespeichert ...", task, success)

    def build_sync_plan(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return

        def task() -> SyncPlan:
            self._download_missing_dependency_files()
            return self.services.sync_service.build_plan(device_path)

        def success(plan: SyncPlan) -> None:
            self.current_device_path = device_path
            self.current_plan = plan
            self._show_plan(plan)
            self.update_device_storage_status()
            self._set_status("Sync-Vorschlag erstellt")

        self._run_background("Sync-Vorschlag wird erstellt ...", task, success)

    def execute_sync_plan(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return
        plan = self.current_plan
        if plan is None:
            self._show_info("Bitte erst einen Sync-Vorschlag erstellen.")
            return
        replace_count = sum(1 for operation in plan.operations if operation.action == SyncAction.REPLACE)
        if replace_count:
            answer = QMessageBox.question(
                self,
                "Dateien ersetzen",
                f"{replace_count} Datei(en) würden ersetzt. Fortfahren?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        def task() -> int:
            executed = self.services.sync_service.execute_plan(
                device_path,
                plan,
                allow_replace=True,
                allow_remove=False,
            )
            return len(executed)

        def success(count: int) -> None:
            self.reload_device_inventory()
            self._set_status(f"{count} Sync-Operationen ausgeführt")

        self._run_background("Synchronisation läuft ...", task, success)

    def remove_selected_device_files(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return
        file_names = self._selected_catalog_file_names()
        if not file_names:
            self._show_info("Bitte wähle mindestens einen im Katalog installierten Titel aus.")
            return
        answer = QMessageBox.question(
            self,
            "Vom Stift löschen",
            f"{len(file_names)} .gme-Datei(en) werden vom Stift gelöscht. Fortfahren?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        plan = self.services.sync_service.build_remove_plan(device_path, file_names)

        def task() -> int:
            return len(
                self.services.sync_service.execute_plan(
                    device_path,
                    plan,
                    allow_replace=False,
                    allow_remove=True,
                )
            )

        def success(count: int) -> None:
            self.reload_device_inventory()
            self._set_status(f"{count} Datei(en) gelöscht")

        self._run_background("Dateien werden gelöscht ...", task, success)

    def show_selected_title_details(self) -> None:
        ids = self._selected_catalog_title_ids()
        if not ids:
            self.detail_text.clear()
            return
        title = self.services.catalog_service.get_title(min(ids))
        if title is None:
            self.detail_text.clear()
            return
        downloaded = "ja" if self.services.download_service.is_downloaded(title) else "nein"
        installed = (
            "ja"
            if title.file_name.casefold() in self._current_device_file_names()
            else "nein oder kein Stift gelesen"
        )
        warnings = self.services.rules_engine.content_warnings(title)
        detail = [
            f"Name: {title.name}",
            f"Kategorie: {title.category}",
            f"Serie: {title.series or '-'}",
            f"Datei: {title.file_name}",
            f"Downloadstatus: {downloaded}",
            f"Installationsstatus: {installed}",
            f"Quelle: {title.download_url}",
        ]
        if title.image_url:
            detail.append(f"Bild: {title.image_url}")
        if warnings:
            detail.append("Hinweise: " + " ".join(warnings))
        self.detail_text.setPlainText("\n".join(detail))

    def choose_device_path(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "tiptoi-Stift auswählen")
        if not selected:
            return
        self.device_path_input.setText(selected)
        self.current_device_path = Path(selected)
        self.reload_device_inventory()

    def _device_candidate_selected(self, index: int) -> None:
        candidate = self.device_candidates.itemData(index)
        if isinstance(candidate, DeviceCandidate):
            self._apply_device_candidate(candidate)

    def _apply_device_candidate(self, candidate: DeviceCandidate) -> None:
        self.device_path_input.setText(str(candidate.path))
        self.current_device_path = candidate.path
        self.update_device_storage_status()

    def _selected_device_path(self) -> Path | None:
        text = self.device_path_input.text().strip()
        if not text and self.current_device_path:
            return self.current_device_path
        if not text:
            self._show_info("Bitte wähle zuerst ein Ziel-Laufwerk aus.")
            return None
        try:
            resolved = self.services.mount_resolver.resolve(text)
            self.current_device_path = resolved
            self.update_device_storage_status()
            return resolved
        except TiptoiManagerError as exc:
            self._show_error(str(exc))
            return None

    def _build_and_execute_selected_plan(self, device_path: Path, title_ids: set[int]) -> None:
        def task() -> SyncPlan:
            self._download_missing_dependency_files(title_ids)
            return self.services.sync_service.build_plan(
                device_path,
                selected_title_ids=title_ids,
                include_all_downloads=False,
            )

        def success(plan: SyncPlan) -> None:
            actionable = [
                operation
                for operation in plan.operations
                if operation.action in {SyncAction.INSTALL, SyncAction.REPLACE}
            ]
            if not actionable:
                self._show_plan(plan)
                self._show_info("Für die Auswahl gibt es keine installierbaren lokalen Dateien.")
                return
            self.current_plan = plan
            self._show_plan(plan)
            self.execute_sync_plan()

        self._run_background("Installationsplan wird vorbereitet ...", task, success)

    def _download_missing_dependency_files(self, title_ids: set[int] | None = None) -> int:
        titles = self._titles_for_dependency_check(title_ids)
        completed_downloads = {
            download.local_path.name.casefold()
            for download in self.services.repository.list_downloads()
            if download.status == DownloadStatus.COMPLETED and download.local_path.exists()
        }
        downloaded = 0
        for title in titles:
            for dependency in self.services.rules_engine.dependencies_for(title):
                required_key = dependency.required_file_name.casefold()
                if required_key in completed_downloads:
                    continue
                dependency_title = self.services.catalog_service.get_title_by_file_name(
                    dependency.required_file_name
                )
                if dependency_title is None:
                    known_title = self.services.rules_engine.known_dependency_title(
                        dependency.required_file_name
                    )
                    if known_title is None:
                        continue
                    dependency_title = self.services.catalog_service.ensure_title(known_title)
                self.services.download_service.download_title(dependency_title)
                completed_downloads.add(required_key)
                downloaded += 1
        return downloaded

    def _titles_for_dependency_check(self, title_ids: set[int] | None = None) -> list[Title]:
        if title_ids is not None:
            return [
                title
                for title_id in title_ids
                if (title := self.services.catalog_service.get_title(title_id)) is not None
            ]
        titles: list[Title] = []
        for download in self.services.repository.list_downloads():
            if download.status != DownloadStatus.COMPLETED or not download.local_path.exists():
                continue
            title = self.services.catalog_service.get_title(download.title_id)
            if title is not None:
                titles.append(title)
        return titles

    def _show_device_files(self, files: list[Any]) -> None:
        self.device_files_table.setRowCount(len(files))
        for row, file in enumerate(files):
            title = (
                self.services.catalog_service.get_title(file.title_id)
                if file.title_id is not None
                else None
            )
            self._set_item(self.device_files_table, row, 0, file.file_name, file.file_name)
            self._set_item(self.device_files_table, row, 1, _format_bytes(file.file_size), file.file_name)
            self._set_item(
                self.device_files_table,
                row,
                2,
                file.modified_at.astimezone().strftime("%Y-%m-%d %H:%M"),
                file.file_name,
            )
            self._set_item(
                self.device_files_table,
                row,
                3,
                title.name if title else "nicht zugeordnet",
                file.file_name,
            )
        self.device_files_table.resizeColumnsToContents()

    def _show_plan(self, plan: SyncPlan) -> None:
        lines: list[str] = []
        for operation in plan.operations:
            label = {
                SyncAction.INSTALL: "Installieren",
                SyncAction.REPLACE: "Ersetzen",
                SyncAction.REMOVE: "Löschen",
                SyncAction.KEEP: "Behalten",
                SyncAction.WARNING: "Hinweis",
            }[operation.action]
            lines.append(f"{label}: {operation.file_name} - {operation.message}")
        if plan.unknown_device_files:
            lines.append("")
            lines.append("Nicht zugeordnete Dateien auf dem Stift werden nicht automatisch gelöscht:")
            for file in plan.unknown_device_files:
                lines.append(f"- {file.file_name} ({_format_bytes(file.file_size)})")
        if not lines:
            lines.append("Keine Änderungen erforderlich.")
        self.plan_text.setPlainText("\n".join(lines))

    def _current_device_file_names(self) -> set[str]:
        if self.current_device_path is None or not self.current_device_path.exists():
            return set()
        try:
            return {
                file.file_name.casefold()
                for file in self.services.sync_service.inventory_device(self.current_device_path)
            }
        except TiptoiManagerError:
            return set()

    def _selected_catalog_title_ids(self) -> set[int]:
        ids: set[int] = set()
        if self.catalog_views.currentWidget() == self.catalog_tiles:
            for item in self.catalog_tiles.selectedItems():
                value = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(value, int):
                    ids.add(value)
            return ids
        for item in self.catalog_table.selectedItems():
            value = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(value, int):
                ids.add(value)
        return ids

    def _selected_catalog_file_names(self) -> set[str]:
        selected_ids = self._selected_catalog_title_ids()
        file_names: set[str] = set()
        device_names = self._current_device_file_names()
        for title_id in selected_ids:
            title = self.services.catalog_service.get_title(title_id)
            if title is None:
                continue
            if title.file_name.casefold() in device_names:
                file_names.add(title.file_name)
        return file_names

    def _selected_device_file_names(self) -> set[str]:
        names: set[str] = set()
        for item in self.device_files_table.selectedItems():
            value = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(value, str) and value.lower().endswith(".gme"):
                names.add(value)
        return names

    def _set_item(self, table: QTableWidget, row: int, column: int, text: str, data: Any) -> None:
        item = QTableWidgetItem(text)
        item.setData(Qt.ItemDataRole.UserRole, data)
        item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
        table.setItem(row, column, item)

    def _set_image_item(self, table: QTableWidget, row: int, column: int, title: Title) -> None:
        text = "kein Bild" if not title.image_url else "lädt ..."
        item = QTableWidgetItem(text)
        item.setData(Qt.ItemDataRole.UserRole, title.id)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
        table.setItem(row, column, item)
        cached = self.services.image_cache.cached_path(title.image_url)
        if title.id is not None and cached is not None:
            self._set_catalog_image_icon(title.id, cached)

    def _add_catalog_tile(self, title: Title, *, downloaded: str, installed: str) -> None:
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, title.id)
        item.setText(f"{title.name}\n{title.category}\nDownload: {downloaded}\nStift: {installed}")
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setSizeHint(QSize(180, 210))
        cached = self.services.image_cache.cached_path(title.image_url)
        if cached is not None:
            pixmap = QPixmap(str(cached))
            if not pixmap.isNull():
                item.setIcon(self._catalog_icon(pixmap))
        self.catalog_tiles.addItem(item)

    def _queue_catalog_images(self, titles: list[Title]) -> None:
        for title in titles:
            if title.id is None or not title.image_url:
                continue
            if self.services.image_cache.cached_path(title.image_url) is not None:
                continue
            self._pending_image_items.setdefault(title.id, title.image_url)
        self._start_catalog_image_task()

    def _start_catalog_image_task(self) -> None:
        if self._image_task_running or not self._pending_image_items:
            return
        batch: dict[int, str] = {}
        for title_id in list(self._pending_image_items)[:64]:
            batch[title_id] = self._pending_image_items.pop(title_id)
        self._image_task_running = True

        def task() -> dict[int, Path]:
            return self.services.image_cache.cache_many(batch)

        def success(images: dict[int, Path]) -> None:
            self._image_task_running = False
            for title_id, path in images.items():
                self._set_catalog_image_icon(title_id, path)
            if self._pending_image_items:
                self._start_catalog_image_task()
            else:
                self._set_status("Titelbilder geladen")

        self._run_background("Titelbilder werden geladen ...", task, success)

    def _set_catalog_image_icon(self, title_id: int, path: Path) -> None:
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return
        icon = self._catalog_icon(pixmap)
        for row in range(self.catalog_table.rowCount()):
            item = self.catalog_table.item(row, 0)
            if item is None or item.data(Qt.ItemDataRole.UserRole) != title_id:
                continue
            item.setIcon(icon)
            item.setText("")
        for index in range(self.catalog_tiles.count()):
            item = self.catalog_tiles.item(index)
            if item is None or item.data(Qt.ItemDataRole.UserRole) != title_id:
                continue
            item.setIcon(icon)

    def _catalog_icon(self, pixmap: QPixmap) -> QIcon:
        return QIcon(
            pixmap.scaled(
                128,
                128,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _run_background(
        self,
        status: str,
        function: Callable[[], Any],
        on_success: Callable[[Any], None],
        *,
        show_progress: bool = True,
    ) -> None:
        if show_progress:
            self._set_status(status)
            self.progress.setRange(0, 0)
        thread = QThread(self)
        worker = _Worker(function)
        controller = _TaskController(self, thread, worker, on_success, show_progress)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(controller.handle_finished, Qt.ConnectionType.QueuedConnection)
        worker.failed.connect(controller.handle_failed, Qt.ConnectionType.QueuedConnection)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        self._threads.append(thread)
        self._task_controllers.append(controller)
        thread.start()

    def _background_success(
        self,
        controller: _TaskController,
        result: Any,
    ) -> None:
        on_success = controller.on_success
        show_progress = controller.show_progress
        self._finish_task(controller)
        if show_progress:
            self.progress.setRange(0, 1)
            self.progress.setValue(1)
        on_success(result)

    def _background_failed(self, controller: _TaskController, message: str) -> None:
        show_progress = controller.show_progress
        self._finish_task(controller)
        if show_progress:
            self.progress.setRange(0, 1)
            self.progress.setValue(1)
            self._set_status("Fehler")
            self._show_error(message)

    @Slot()
    def _finish_all_tasks(self) -> None:
        for controller in list(self._task_controllers):
            self._finish_task(controller)

    def _finish_task(self, controller: _TaskController) -> None:
        thread = controller.thread
        if thread.isRunning():
            thread.quit()
            thread.wait()
        if isinstance(thread, QThread) and thread in self._threads:
            self._threads.remove(thread)
        if controller in self._task_controllers:
            self._task_controllers.remove(controller)
        controller.deleteLater()
        thread.deleteLater()

    def _set_status(self, message: str) -> None:
        self.status_label.setText(message)

    def _show_info(self, message: str) -> None:
        QMessageBox.information(self, "tiptoi Manager", message)

    def _show_error(self, message: str) -> None:
        QMessageBox.critical(self, "tiptoi Manager", message)


def _format_bytes(value: int) -> str:
    units = ("B", "KB", "MB", "GB")
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{value} B"
