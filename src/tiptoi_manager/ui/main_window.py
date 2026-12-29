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
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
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
        window: MainWindow,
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
        self._device_names: set[str] | None = None
        self._threads: list[QThread] = []
        self._task_controllers: list[_TaskController] = []
        self._image_task_running = False
        self._pending_image_items: dict[int, str] = {}
        self._device_poll_running = False

        self.setWindowTitle("tiptoi Manager")
        self.setStyleSheet("""
            QMainWindow, QDialog, QWidget#page { background: #f3f6f7; }
            QWidget { color: #183443; font-size: 14px; }
            QLabel#brand { font-size: 24px; font-weight: bold; color: #bc4814; }
            QLabel#heading { font-size: 19px; font-weight: bold; }
            QLabel#muted { color: #526b76; }
            QFrame#panel, QTableWidget, QListWidget, QPlainTextEdit {
                background: white; border: 1px solid #d5e0e4; border-radius: 9px;
            }
            QPlainTextEdit { padding: 6px; }
            QFrame#panel QPlainTextEdit { border: none; padding: 0; }
            QLineEdit, QComboBox, QPushButton {
                background: white; border: 1px solid #c5d3d9; border-radius: 7px;
                padding: 8px 12px;
            }
            QPushButton { font-weight: 600; }
            QPushButton:hover, QComboBox:hover { background: #e6f1f3; }
            QPushButton#primary { background: #b9430e; color: white; border-color: #b9430e; }
            QPushButton#primary:hover { background: #913207; }
            QPushButton#primary:disabled {
                background: #e8edef; color: #657780; border-color: #dce5e9;
            }
            QComboBox::drop-down { width: 20px; }
            QPushButton#danger { color: #ac3030; }
            QPushButton:disabled, QComboBox:disabled {
                color: #657780; background: #e8edef; border-color: #dce5e9;
            }
            QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 1px solid #127482; }
            QTabWidget::pane { border: none; }
            QTabBar::tab {
                padding: 12px 20px; color: #526b76; border-bottom: 3px solid transparent;
                font-weight: 600;
            }
            QTabBar::tab:selected { color: #a83b09; border-color: #d95213; }
            QTabBar::tab:hover { background: #e6eef1; }
            QHeaderView::section {
                background: #e6eef1; border: none; padding: 10px 6px; font-weight: 600;
            }
            QTableWidget::item, QListWidget::item { padding: 5px; }
            QTableWidget::item:selected, QListWidget::item:selected {
                background: #cce9ec; color: #123f48;
            }
            QTableWidget::item:hover, QListWidget::item:hover { background: #eaf5f6; }
            QProgressBar { background: #dce5e9; border: none; border-radius: 4px; }
            QProgressBar::chunk { background: #08737c; border-radius: 4px; }
        """)
        self.status_label = QLabel("Bereit")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedSize(130, 8)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.progress)
        self._build_menu()

        root = QWidget()
        root.setObjectName("page")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(22, 12, 22, 8)
        header = QHBoxLayout()
        header.addWidget(self._label("tiptoi Manager", "brand"))
        header.addStretch()
        self.device_storage_progress = QProgressBar()
        self.device_storage_progress.setFixedSize(90, 8)
        self.device_storage_progress.setTextVisible(False)
        header.addWidget(self.device_storage_progress)
        self.device_storage_label = QLabel()
        header.addWidget(self.device_storage_label)
        self.device_button = self._button("Stift verbinden", lambda: self.tabs.setCurrentIndex(2))
        header.addWidget(self.device_button)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_catalog_tab(), "Katalog")
        self.tabs.addTab(self._build_library_tab(), "Bibliothek")
        self.tabs.addTab(self._build_device_tab(), "Mein Stift")
        self.tabs.addTab(self._build_settings_tab(), "Einstellungen")
        self.tabs.currentChanged.connect(self._tab_changed)
        layout.addWidget(self.tabs)
        self.setCentralWidget(root)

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

    def _label(self, text: str, role: str = "muted") -> QLabel:
        label = QLabel(text)
        label.setObjectName(role)
        label.setTextFormat(Qt.TextFormat.PlainText)
        return label

    def _button(self, text: str, action: Callable, role: str = "") -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(role)
        button.clicked.connect(action)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def _table(self, columns: list[str], stretch: int) -> QTableWidget:
        table = QTableWidget(0, len(columns))
        table.setHorizontalHeaderLabels(columns)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(44)
        table.setShowGrid(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        return table

    def _build_catalog_tab(self) -> QWidget:
        widget = QWidget()
        widget.setObjectName("page")
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)
        toolbar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Titel oder Dateiname suchen")
        self.search_input.setMinimumWidth(180)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.reload_catalog_table)
        toolbar.addWidget(self.search_input, 1)
        self.category_filter = QComboBox()
        self.category_filter.setMaximumWidth(200)
        self.category_filter.currentTextChanged.connect(self.reload_catalog_table)
        toolbar.addWidget(self.category_filter)
        self.download_filter = QComboBox()
        self.download_filter.addItem("Alle Downloads", "all")
        self.download_filter.addItem("Heruntergeladen", "local")
        self.download_filter.addItem("Noch nicht geladen", "missing")
        self.download_filter.currentIndexChanged.connect(self.reload_catalog_table)
        toolbar.addWidget(self.download_filter)
        self.device_status_filter = QComboBox()
        self.device_status_filter.addItem("Stiftstatus", "all")
        self.device_status_filter.addItem("Auf dem Stift", "installed")
        self.device_status_filter.addItem("Fehlt auf dem Stift", "missing")
        self.device_status_filter.currentIndexChanged.connect(self.reload_catalog_table)
        toolbar.addWidget(self.device_status_filter)
        layout.addLayout(toolbar)

        row = QHBoxLayout()
        self.result_count = self._label("", "heading")
        row.addWidget(self.result_count)
        row.addStretch()
        self.catalog_view_selector = QComboBox()
        self.catalog_view_selector.addItems(["Liste", "Kacheln"])
        self.catalog_view_selector.currentIndexChanged.connect(self._catalog_view_changed)
        row.addWidget(self.catalog_view_selector)
        self.refresh_button = self._button("Katalog aktualisieren", self.refresh_catalog)
        row.addWidget(self.refresh_button)
        layout.addLayout(row)

        self.catalog_table = self._table(["", "Titel", "Kategorie", "Computer", "Stift"], 1)
        self.catalog_table.setMinimumWidth(550)
        self.catalog_table.setIconSize(QSize(56, 56))
        for column, width in [(0, 70), (2, 135), (3, 110), (4, 110)]:
            self.catalog_table.setColumnWidth(column, width)
        self.catalog_table.sortItems(1, Qt.SortOrder.AscendingOrder)
        self.catalog_table.setSortingEnabled(True)
        self.catalog_table.itemSelectionChanged.connect(self.show_selected_title_details)

        self.catalog_tiles = QListWidget()
        self.catalog_tiles.setViewMode(QListWidget.ViewMode.IconMode)
        self.catalog_tiles.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.catalog_tiles.setMovement(QListWidget.Movement.Static)
        self.catalog_tiles.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.catalog_tiles.setIconSize(QSize(128, 128))
        self.catalog_tiles.setGridSize(QSize(190, 220))
        self.catalog_tiles.setWordWrap(True)
        self.catalog_tiles.itemSelectionChanged.connect(self.show_selected_title_details)

        self.catalog_views = QStackedWidget()
        self.catalog_views.addWidget(self.catalog_table)
        self.catalog_views.addWidget(self.catalog_tiles)
        empty = QFrame()
        empty.setObjectName("panel")
        empty_layout = QVBoxLayout(empty)
        self.empty_title = self._label("", "heading")
        self.empty_hint = self._label("")
        self.empty_hint.setWordWrap(True)
        empty_layout.addStretch()
        for label in (self.empty_title, self.empty_hint):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_layout.addWidget(label)
        self.empty_action = self._button("", self._empty_action, "primary")
        empty_layout.addWidget(self.empty_action, alignment=Qt.AlignmentFlag.AlignCenter)
        empty_layout.addStretch()
        self.catalog_views.addWidget(empty)

        panel = QFrame()
        panel.setObjectName("panel")
        panel.setFixedWidth(286)
        details = QVBoxLayout(panel)
        details.setContentsMargins(18, 18, 18, 18)
        details.setSpacing(10)
        self.selection_title = self._label("", "heading")
        self.selection_title.setWordWrap(True)
        details.addWidget(self.selection_title)
        self.detail_text = QPlainTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMinimumHeight(60)
        details.addWidget(self.detail_text, 1)
        self.install_button = self._button(
            "Auf Stift übertragen", self.install_selected_titles, "primary"
        )
        self.download_button = self._button("Auf Computer speichern", self.download_selected_titles)
        self.import_button = self._button(
            "Vom Stift kopieren", self.import_selected_titles_from_device
        )
        self.remove_button = self._button(
            "Vom Stift löschen", self.remove_selected_device_files, "danger"
        )
        self.action_hint = self._label("")
        self.action_hint.setWordWrap(True)
        for control in (
            self.install_button,
            self.download_button,
            self.import_button,
            self.remove_button,
            self.action_hint,
        ):
            details.addWidget(control)
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.catalog_views, 1)
        self.selection_panel = panel
        body.addWidget(panel)
        layout.addLayout(body, 1)
        return widget

    def _empty_action(self) -> None:
        if self.search_input.text() or any(
            combo.currentIndex()
            for combo in (self.category_filter, self.download_filter, self.device_status_filter)
        ):
            self.search_input.clear()
            for combo in (self.category_filter, self.download_filter, self.device_status_filter):
                combo.setCurrentIndex(0)
        else:
            self.refresh_catalog()

    def _tab_changed(self, index: int) -> None:
        if index == 1:
            self.reload_library_table()

    def _build_library_tab(self) -> QWidget:
        widget = QWidget()
        widget.setObjectName("page")
        layout = QVBoxLayout(widget)
        self.library_hint = self._label("", "heading")
        layout.addWidget(self.library_hint)
        self.library_table = self._table(["Titel", "Datei", "Größe", "Status", "Gespeichert"], 0)
        self.library_table.setColumnWidth(1, 220)
        self.library_table.setColumnWidth(4, 160)
        layout.addWidget(self.library_table)
        self.library_install = self._button(
            "Auf Stift übertragen", self.install_selected_titles, "primary"
        )
        self.library_table.itemSelectionChanged.connect(self._update_library_actions)
        layout.addWidget(self.library_install, alignment=Qt.AlignmentFlag.AlignRight)
        return widget

    def _update_library_actions(self) -> None:
        selected = self.library_table.selectedItems()
        ready = bool(selected) and all(
            item.data(Qt.ItemDataRole.UserRole) in self._downloaded_ids for item in selected
        )
        self.library_install.setEnabled(ready and self._device_names is not None)
        self.library_install.setToolTip(
            "Zuerst einen Stift verbinden" if self._device_names is None else ""
        )

    def _update_device_actions(self) -> None:
        ready = self._device_names is not None
        self.device_remove.setEnabled(ready and bool(self._selected_device_file_names()))
        self.plan_button.setEnabled(ready and bool(self._downloaded_ids))

    def _build_device_tab(self) -> QWidget:
        widget = QWidget()
        widget.setObjectName("page")
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)
        self.connection_title = self._label("Stift verbinden", "heading")
        layout.addWidget(self.connection_title)
        self.connection_hint = self._label(
            "Stift per USB anschließen oder den Ordner des Stifts auswählen."
        )
        layout.addWidget(self.connection_hint)
        selector = QHBoxLayout()
        self.device_path_input = QLineEdit()
        self.device_path_input.setReadOnly(True)
        self.device_path_input.setPlaceholderText("Kein Stift ausgewählt")
        selector.addWidget(self.device_path_input, 1)
        selector.addWidget(self._button("Ordner auswählen", self.choose_device_path))
        selector.addWidget(self._button("Stift suchen", self.discover_devices))
        self.inventory_button = self._button("Inhalt aktualisieren", self.reload_device_inventory)
        selector.addWidget(self.inventory_button)
        layout.addLayout(selector)
        self.device_candidates = QComboBox()
        self.device_candidates.activated.connect(self._device_candidate_selected)
        self.device_candidates.hide()
        layout.addWidget(self.device_candidates)
        self.device_heading = self._label("Inhalt des Stifts", "heading")
        layout.addWidget(self.device_heading)
        self.device_files_table = self._table(["Titel", "Datei", "Größe", "Geändert"], 0)
        self.device_files_table.setColumnWidth(1, 250)
        self.device_files_table.setColumnWidth(3, 160)
        layout.addWidget(self.device_files_table, 1)
        actions = QHBoxLayout()
        self.device_remove = self._button(
            "Vom Stift löschen", self.remove_selected_device_files, "danger"
        )
        self.device_files_table.itemSelectionChanged.connect(self._update_device_actions)
        actions.addWidget(self.device_remove)
        actions.addStretch()
        self.plan_button = self._button("Bibliothek abgleichen", self.build_sync_plan, "primary")
        actions.addWidget(self.plan_button)
        layout.addLayout(actions)
        layout.addWidget(
            self._label(
                "Vor dem Übertragen siehst du, welche Dateien hinzukommen oder ersetzt werden."
            )
        )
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
        self.reload_library_table()
        self.update_device_storage_status()

    def update_device_storage_status(self) -> None:
        connected = self.current_device_path is not None and self.current_device_path.exists()
        self.device_button.setText("Mein Stift" if connected else "Stift verbinden")
        self.device_button.setToolTip(str(self.current_device_path) if connected else "")
        self.connection_title.setText("Verbundener Stift" if connected else "Stift verbinden")
        self.connection_hint.setVisible(not connected)
        self.device_storage_progress.setVisible(connected)
        self.inventory_button.setEnabled(connected)
        self._update_device_actions()
        self._update_library_actions()
        if not connected:
            self.device_storage_label.setText("Kein Stift verbunden")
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
            f"{_format_bytes(usage.free)} frei von {_format_bytes(usage.total)}"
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
        self._downloaded_ids = downloaded_ids
        device_names = self._device_names or set()
        self._update_device_actions()
        self._update_library_actions()
        self.device_status_filter.setEnabled(self._device_names is not None)
        if self._device_names is None:
            self.device_status_filter.blockSignals(True)
            self.device_status_filter.setCurrentIndex(0)
            self.device_status_filter.blockSignals(False)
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
                    "Gespeichert" if is_downloaded else "Offen",
                    "Installiert"
                    if is_installed
                    else "Fehlt"
                    if self._device_names is not None
                    else "—",
                )
            )

        self._visible_titles = {title.id: title for title, _, _ in rows}
        selected = self._selected_catalog_title_ids()
        self.catalog_table.blockSignals(True)
        self.catalog_table.clearSelection()
        self.result_count.setText(f"{len(rows)} Titel")
        self.catalog_views.setCurrentIndex(self.catalog_view_selector.currentIndex() if rows else 2)
        if not rows:
            filtered = bool(
                search or category or download_filter != "all" or device_filter != "all"
            )
            self.empty_title.setText("Keine Treffer" if filtered else "Dein Katalog ist leer")
            self.empty_hint.setText(
                "Versuche einen anderen Suchbegriff oder setze die Filter zurück."
                if filtered
                else "Lade die verfügbaren Titel von Ravensburger."
            )
            self.empty_action.setText("Filter zurücksetzen" if filtered else "Katalog laden")
        self.selection_panel.setVisible(bool(rows))
        self.refresh_button.setVisible(bool(rows))
        self.catalog_view_selector.setEnabled(bool(rows))
        sort_column = self.catalog_table.horizontalHeader().sortIndicatorSection()
        sort_order = self.catalog_table.horizontalHeader().sortIndicatorOrder()
        self.catalog_table.setSortingEnabled(False)
        self.catalog_table.setRowCount(len(rows))
        self.catalog_tiles.blockSignals(True)
        self.catalog_tiles.clear()
        for row, (title, downloaded, installed) in enumerate(rows):
            self.catalog_table.setRowHeight(row, 68)
            self._set_image_item(self.catalog_table, row, 0, title)
            for column, value in enumerate((title.name, title.category, downloaded, installed), 1):
                self._set_item(self.catalog_table, row, column, value, title.id)
            self._add_catalog_tile(title, downloaded=downloaded, installed=installed)
        self.catalog_table.setSortingEnabled(True)
        if sort_column >= 0:
            self.catalog_table.sortItems(sort_column, sort_order)
        self._restore_selection(selected)
        self.catalog_table.blockSignals(False)
        self.catalog_tiles.blockSignals(False)
        self.show_selected_title_details()
        self._queue_catalog_images([title for title, _, _ in rows])

    def _restore_selection(self, selected: set[int]) -> None:
        if not selected:
            return
        for row in range(self.catalog_table.rowCount()):
            item = self.catalog_table.item(row, 1)
            if item.data(Qt.ItemDataRole.UserRole) in selected:
                for column in range(self.catalog_table.columnCount()):
                    self.catalog_table.item(row, column).setSelected(True)
        for index in range(self.catalog_tiles.count()):
            tile = self.catalog_tiles.item(index)
            tile.setSelected(tile.data(Qt.ItemDataRole.UserRole) in selected)

    def _catalog_view_changed(self, index: int) -> None:
        selected = self._selected_catalog_title_ids()
        self.catalog_views.setCurrentIndex(index)
        self.catalog_table.clearSelection()
        self.catalog_tiles.clearSelection()
        self._restore_selection(selected)
        self.show_selected_title_details()

    def reload_library_table(self) -> None:
        downloads = self.services.library_service.list_downloads(existing_only=False)
        self.library_hint.setText(
            "Auf diesem Computer" if downloads else "Speichere zuerst einen Titel im Katalog."
        )
        self.library_table.clearSelection()
        self.library_table.setRowCount(len(downloads))
        statuses = {
            DownloadStatus.COMPLETED: "Gespeichert",
            DownloadStatus.FAILED: "Fehler",
            DownloadStatus.DOWNLOADING: "Lädt",
            DownloadStatus.MISSING: "Fehlt",
        }
        for row, download in enumerate(downloads):
            title = self.services.catalog_service.get_title(download.title_id)
            status = statuses[download.status] if download.local_path.exists() else "Fehlt"
            values = (
                title.name if title else download.local_path.name,
                download.local_path.name,
                _format_bytes(download.file_size),
                status,
                download.downloaded_at.astimezone().strftime("%d.%m.%Y %H:%M"),
            )
            for column, value in enumerate(values):
                self._set_item(self.library_table, row, column, value, download.title_id)
        self._update_library_actions()

    def reload_device_inventory(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return

        def task() -> list[Any]:
            return self.services.sync_service.inventory_device(device_path)

        def success(files: list[Any]) -> None:
            if device_path != self.current_device_path:
                return
            self._device_names = {file.file_name.casefold() for file in files}
            self._show_device_files(files)
            self.reload_catalog_table()
            self.update_device_storage_status()
            self._set_status("Stiftinhalt aktualisiert")

        self._run_background("Stiftinhalt wird gelesen ...", task, success)

    def refresh_catalog(self) -> None:
        def task() -> Any:
            return self.services.catalog_service.refresh()

        def success(result: Any) -> None:
            self.reload_category_filter()
            self.reload_catalog_table()
            self._set_status(
                f"Katalog aktualisiert: {result.imported} importiert, {result.total} gesamt"
            )

        self._run_background("Katalog wird aktualisiert ...", task, success)

    def discover_devices(self) -> None:
        def task() -> list[DeviceCandidate]:
            return self.services.device_locator.discover()

        def success(candidates: list[DeviceCandidate]) -> None:
            tiptoi_candidates = self._tiptoi_device_candidates(candidates)
            self._show_device_candidates(tiptoi_candidates)
            if tiptoi_candidates:
                self._apply_device_candidate(tiptoi_candidates[0])
                self.reload_device_inventory()
                return
            self._set_status("Kein Stift gefunden. Prüfe die USB-Verbindung oder wähle den Ordner.")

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
            if self.progress.isVisible():
                return
            if self.current_device_path is not None and not self.current_device_path.exists():
                self._set_device(None)
            best = self._best_auto_device_candidate(tiptoi_candidates)
            if best is not None and self.current_device_path is None:
                self._apply_device_candidate(best)
                self.reload_device_inventory()

        self._run_background("Geräte werden gesucht ...", task, success, show_progress=False)

    def _show_device_candidates(self, candidates: list[DeviceCandidate]) -> None:
        current_path = self.current_device_path
        self.device_candidates.blockSignals(True)
        self.device_candidates.clear()
        self.device_candidates.setVisible(
            len(candidates) > 1 or bool(candidates and current_path != candidates[0].path)
        )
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
        title_ids = self._selected_catalog_title_ids() - self._downloaded_ids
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
        if self.tabs.currentIndex() == 1:
            title_ids = {
                item.data(Qt.ItemDataRole.UserRole) for item in self.library_table.selectedItems()
            }
        else:
            title_ids = self._selected_catalog_title_ids()
        if title_ids:
            self._prepare_transfer(device_path, title_ids)

    def import_selected_titles_from_device(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return
        selected_ids = self._selected_catalog_title_ids()
        if not selected_ids:
            self._show_info("Bitte wähle mindestens einen auf dem Stift installierten Titel aus.")
            return
        device_names = self._device_names or set()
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
            self.reload_library_table()
            self._set_status(f"{count} Titel vom Stift gespeichert")

        if any(title.id in self._downloaded_ids for title in titles):
            answer = QMessageBox.question(
                self,
                "Dateien ersetzen",
                "Beim Kopieren werden bereits gespeicherte Dateien auf dem Computer ersetzt. "
                "Fortfahren?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._run_background("Titel werden vom Stift gespeichert ...", task, success)

    def build_sync_plan(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return

        self._prepare_transfer(device_path, None)

    def _prepare_transfer(self, device_path: Path, title_ids: set[int] | None) -> None:
        def task() -> SyncPlan:
            for title_id in title_ids or ():
                title = self.services.catalog_service.get_title(title_id)
                if title and not self.services.download_service.is_downloaded(title):
                    self.services.download_service.download_title(title)
            self._download_missing_dependency_files(title_ids)
            return self.services.sync_service.build_plan(
                device_path, selected_title_ids=title_ids, include_all_downloads=title_ids is None
            )

        def success(plan: SyncPlan) -> None:
            self._reload_all_views()
            self._set_status("Übertragung vorbereitet")
            if self._confirm_transfer(device_path, plan):
                self.execute_sync_plan(device_path, plan)
            else:
                self._set_status("Keine Dateien übertragen")

        self._run_background("Titel und benötigte Dateien werden vorbereitet …", task, success)

    def execute_sync_plan(self, device_path: Path, plan: SyncPlan) -> None:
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
            self._set_status(f"{_file_count(count)} übertragen")

        self._run_background("Dateien werden auf den Stift übertragen …", task, success)

    def remove_selected_device_files(self) -> None:
        device_path = self._selected_device_path()
        if device_path is None:
            return
        file_names = (
            self._selected_device_file_names()
            if self.tabs.currentIndex() == 2
            else self._selected_catalog_file_names()
        )
        if not file_names:
            self._show_info("Bitte wähle mindestens einen im Katalog installierten Titel aus.")
            return
        answer = QMessageBox.question(
            self,
            "Vom Stift löschen",
            f"Diese Dateien von {device_path} löschen?\n\n" + "\n".join(sorted(file_names)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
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
            self._set_status(f"{_file_count(count)} gelöscht")

        self._run_background("Dateien werden gelöscht ...", task, success)

    def show_selected_title_details(self) -> None:
        ids = self._selected_catalog_title_ids()
        titles = [self._visible_titles[title_id] for title_id in ids]
        installed = [
            title for title in titles if title.file_name.casefold() in (self._device_names or set())
        ]
        saved = len(ids & self._downloaded_ids)
        connected = self._device_names is not None
        self.download_button.setEnabled(bool(ids) and saved < len(ids))
        self.install_button.setEnabled(bool(ids) and connected)
        self.import_button.setVisible(bool(installed))
        self.remove_button.setVisible(bool(installed))
        self.action_hint.setText(
            "Stift verbinden, um Titel zu übertragen."
            if not connected
            else "Fehlende Downloads werden vor der Übertragung geladen."
            if saved < len(ids)
            else ""
        )
        if not titles:
            self.selection_title.setText("Titel auswählen")
            self.detail_text.setPlainText(
                "Wähle einen Titel aus, um Details und verfügbare Aktionen zu sehen.\n\n"
                "Für mehrere Titel halte Strg (Mac: ⌘) gedrückt."
            )
            return
        if len(titles) > 1:
            self.selection_title.setText(f"{len(titles)} Titel ausgewählt")
            lines = [f"{saved} auf dem Computer gespeichert"]
            if connected:
                lines.append(f"{len(installed)} auf dem Stift")
            lines.extend(["", *(title.name for title in titles)])
        else:
            title = titles[0]
            self.selection_title.setText(title.name)
            lines = [title.category]
            if title.series:
                lines.append(title.series)
            lines.extend([title.file_name, ""])
            lines.append("Computer: " + ("Gespeichert" if saved else "Noch nicht geladen"))
            if connected:
                lines.append("Stift: " + ("Installiert" if installed else "Fehlt"))
        for title in titles:
            lines.extend(self.services.rules_engine.content_warnings(title))
        self.detail_text.setPlainText("\n".join(lines))

    def choose_device_path(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "tiptoi-Stift auswählen")
        if selected:
            self._set_device(Path(selected))
            self.reload_device_inventory()

    def _device_candidate_selected(self, index: int) -> None:
        candidate = self.device_candidates.itemData(index)
        if isinstance(candidate, DeviceCandidate):
            self._apply_device_candidate(candidate)
            self.reload_device_inventory()

    def _apply_device_candidate(self, candidate: DeviceCandidate) -> None:
        self._set_device(candidate.path)

    def _set_device(self, path: Path | None) -> None:
        self.current_device_path = path.resolve() if path else None
        self.device_path_input.setText(str(path) if path else "")
        self._device_names = None
        self.device_files_table.setRowCount(0)
        self.device_heading.setText("Inhalt des Stifts")
        self.update_device_storage_status()
        self.reload_catalog_table()

    def _selected_device_path(self) -> Path | None:
        if self.current_device_path is None:
            self._show_info("Bitte wähle zuerst einen Stift aus.")
            return None
        try:
            return self.services.mount_resolver.resolve(str(self.current_device_path))
        except TiptoiManagerError as exc:
            self._show_error(str(exc))
            return None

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
        self.device_heading.setText(f"{_file_count(len(files))} auf dem Stift")
        self.device_files_table.clearSelection()
        self.device_files_table.setRowCount(len(files))
        for row, file in enumerate(files):
            title = (
                self.services.catalog_service.get_title(file.title_id)
                if file.title_id is not None
                else None
            )
            values = (
                title.name if title else "Unbekannter Titel",
                file.file_name,
                _format_bytes(file.file_size),
                file.modified_at.astimezone().strftime("%d.%m.%Y %H:%M"),
            )
            for column, value in enumerate(values):
                self._set_item(self.device_files_table, row, column, value, file.file_name)

    def _confirm_transfer(self, device_path: Path, plan: SyncPlan) -> bool:
        dialog = QDialog(self)
        dialog.setWindowTitle("Übertragung prüfen")
        dialog.resize(640, 430)
        layout = QVBoxLayout(dialog)
        layout.addWidget(self._label("Übertragung prüfen", "heading"))
        layout.addWidget(self._label(str(device_path)))
        actions = {
            SyncAction.INSTALL: "Installieren",
            SyncAction.REPLACE: "Ersetzen",
            SyncAction.WARNING: "Hinweis",
            SyncAction.KEEP: "Bereits aktuell",
        }
        changes = [
            op for op in plan.operations if op.action in {SyncAction.INSTALL, SyncAction.REPLACE}
        ]
        lines = [
            f"{actions[op.action]} · {op.file_name}\n{op.message}"
            for op in plan.operations
            if op.action in actions
        ]
        if plan.unknown_device_files:
            lines.append("Unbekannte Dateien bleiben auf dem Stift.")
        preview = QPlainTextEdit()
        preview.setReadOnly(True)
        preview.setPlainText("\n\n".join(lines) or "Keine Änderungen erforderlich.")
        layout.addWidget(preview)
        buttons = QDialogButtonBox()
        cancel = buttons.addButton(
            "Abbrechen" if changes else "Schließen", QDialogButtonBox.ButtonRole.RejectRole
        )
        if changes:
            transfer = buttons.addButton(
                f"{_file_count(len(changes))} übertragen · "
                f"{_format_bytes(plan.copy_bytes_required)}",
                QDialogButtonBox.ButtonRole.AcceptRole,
            )
            transfer.setObjectName("primary")
        cancel.setDefault(True)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        return dialog.exec() == QDialog.DialogCode.Accepted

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
        device_names = self._device_names or set()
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
        item.setToolTip(text)
        item.setData(Qt.ItemDataRole.UserRole, data)
        item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
        table.setItem(row, column, item)

    def _set_image_item(self, table: QTableWidget, row: int, column: int, title: Title) -> None:
        text = ""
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

        self._run_background("Titelbilder werden geladen ...", task, success, show_progress=False)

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
            self.progress.show()
            self.tabs.setEnabled(False)
            self.device_button.setEnabled(False)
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
            self.progress.hide()
            self.tabs.setEnabled(True)
            self.device_button.setEnabled(True)
        on_success(result)

    def _background_failed(self, controller: _TaskController, message: str) -> None:
        show_progress = controller.show_progress
        self._finish_task(controller)
        if show_progress:
            self.progress.hide()
            self.tabs.setEnabled(True)
            self.device_button.setEnabled(True)
            self._reload_all_views()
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


def _file_count(count: int) -> str:
    return "1 Datei" if count == 1 else f"{count} Dateien"


def _format_bytes(value: int) -> str:
    units = ("B", "KB", "MB", "GB")
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{value} B"
