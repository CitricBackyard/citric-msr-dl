"""浏览专辑、曲目并下载的 PySide6 主窗口。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, cast

from citric_msr.types import AlbumBrief, AlbumDetail, AlbumInfo, AlbumSearchItem
from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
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
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..config import DEFAULT_OUTPUT_DIR, AudioFormat, DownloadOptions
from ..models import DownloadProgress, DownloadSummary, TrackResult
from ..text import join_artists
from .workers import (
    AsyncWorker,
    DownloadWorker,
    fetch_album,
    fetch_albums,
    search_albums,
)

__all__ = ["MainWindow"]


class MainWindow(QMainWindow):
    """专辑浏览与下载队列的薄界面。"""

    def __init__(self, *, auto_load: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._workers: set[AsyncWorker] = set()
        self._download_worker: DownloadWorker | None = None
        self._albums: list[AlbumBrief | AlbumSearchItem] = []
        self._current_album: tuple[AlbumInfo, AlbumDetail] | None = None
        self._track_total = 0
        self._tracks_done = 0

        self._build_ui()
        if auto_load:
            self._load_albums()

    # ---- UI construction -------------------------------------------------- #

    def _build_ui(self) -> None:
        self.setWindowTitle("Citric MSR Downloader")
        self.resize(1180, 860)

        central = QWidget(self)
        root = QVBoxLayout(central)

        top = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search albums...")
        self.search_button = QPushButton("Search")
        self.refresh_button = QPushButton("Refresh")
        top.addWidget(self.search_edit, 1)
        top.addWidget(self.search_button)
        top.addWidget(self.refresh_button)
        root.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_album_panel())
        splitter.addWidget(self._build_detail_panel())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([300, 850])
        root.addWidget(splitter, 1)

        self.setCentralWidget(central)

        self.search_button.clicked.connect(self._search)
        self.search_edit.returnPressed.connect(self._search)
        self.refresh_button.clicked.connect(self._load_albums)
        self.album_list.currentItemChanged.connect(self._on_album_selected)
        self.track_table.itemSelectionChanged.connect(self._update_download_buttons)
        self.download_album_button.clicked.connect(self._download_album)
        self.download_song_button.clicked.connect(self._download_song)
        self.browse_button.clicked.connect(self._browse_output)
        self._set_download_buttons(False)

    def _build_album_panel(self) -> QWidget:
        panel = QGroupBox("Albums")
        layout = QVBoxLayout(panel)
        self.album_list = QListWidget()
        self.album_list.setAlternatingRowColors(True)
        layout.addWidget(self.album_list)
        return panel

    def _build_detail_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)

        self.album_title = QLabel("Select an album")
        title_font = self.album_title.font()
        title_font.setBold(True)
        title_font.setPointSize(title_font.pointSize() + 3)
        self.album_title.setFont(title_font)
        self.album_title.setWordWrap(True)
        layout.addWidget(self.album_title)

        self.album_artists = QLabel("")
        self.album_artists.setWordWrap(True)
        layout.addWidget(self.album_artists)

        self.album_intro = QPlainTextEdit()
        self.album_intro.setReadOnly(True)
        self.album_intro.setFixedHeight(84)
        self.album_intro.setFrameShape(QFrame.Shape.NoFrame)
        self.album_intro.setPlaceholderText("No album description")
        self.album_intro.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.album_intro.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.album_intro)

        self.track_table = QTableWidget(0, 3)
        self.track_table.setHorizontalHeaderLabels(["#", "Title", "Artists"])
        self.track_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.track_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.track_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.track_table.verticalHeader().setVisible(False)
        self.track_table.setMinimumHeight(140)
        header = self.track_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.track_table, 1)

        buttons = QHBoxLayout()
        self.download_album_button = QPushButton("Download album")
        self.download_song_button = QPushButton("Download selected song")
        buttons.addWidget(self.download_album_button)
        buttons.addWidget(self.download_song_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        layout.addWidget(self._build_options_panel())
        layout.addWidget(self._build_download_panel())
        return panel

    def _build_options_panel(self) -> QWidget:
        group = QGroupBox("Options")
        form = QFormLayout(group)

        output_row = QHBoxLayout()
        self.output_edit = QLineEdit(str(DEFAULT_OUTPUT_DIR))
        self.browse_button = QPushButton("Browse...")
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(self.browse_button)
        form.addRow("Output folder", output_row)

        self.format_combo = QComboBox()
        for label, value in (
            ("Auto (WAV -> FLAC, MP3 kept)", "auto"),
            ("FLAC", "flac"),
            ("MP3 320k", "mp3"),
            ("Copy original", "copy"),
        ):
            self.format_combo.addItem(label, value)
        form.addRow("Format", self.format_combo)

        self.concurrency_spin = QSpinBox()
        self.concurrency_spin.setRange(1, 8)
        self.concurrency_spin.setValue(2)
        form.addRow("Concurrency", self.concurrency_spin)

        self.ffmpeg_edit = QLineEdit("ffmpeg")
        form.addRow("ffmpeg", self.ffmpeg_edit)

        self.force_check = QCheckBox("Overwrite existing files")
        self.cover_check = QCheckBox("Embed cover")
        self.cover_check.setChecked(True)
        self.lyrics_check = QCheckBox("Embed lyrics and write .lrc")
        self.lyrics_check.setChecked(True)
        form.addRow("", self.force_check)
        form.addRow("", self.cover_check)
        form.addRow("", self.lyrics_check)
        return group

    def _build_download_panel(self) -> QWidget:
        group = QGroupBox("Downloads")
        layout = QVBoxLayout(group)
        self.overall_progress = QProgressBar()
        self.overall_progress.setRange(0, 1)
        self.overall_progress.setValue(0)
        self.active_table = QTableWidget(0, 2)
        self.active_table.setHorizontalHeaderLabels(["File", "Progress"])
        self.active_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.active_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.active_table.verticalHeader().setVisible(False)
        self.active_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.active_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.active_table.setMinimumHeight(70)
        self.active_table.setMaximumHeight(130)
        self.status_label = QLabel("Idle")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        self.log.setMaximumHeight(120)
        self.log.setMinimumHeight(60)
        layout.addWidget(QLabel("Album progress"))
        layout.addWidget(self.overall_progress)
        layout.addWidget(QLabel("Active files"))
        layout.addWidget(self.active_table)
        layout.addWidget(self.status_label)
        layout.addWidget(self.log)
        return group

    # ---- data loading ----------------------------------------------------- #

    def _load_albums(self) -> None:
        self.status_label.setText("Loading albums...")
        worker = AsyncWorker(fetch_albums, self)
        self._start_worker(worker, self._on_albums)

    def _search(self) -> None:
        keyword = self.search_edit.text().strip()
        if not keyword:
            self._load_albums()
            return
        self.status_label.setText(f"Searching for {keyword!r}...")
        worker = AsyncWorker(lambda: search_albums(keyword), self)
        self._start_worker(worker, self._on_albums)

    def _on_albums(self, albums: list[AlbumBrief | AlbumSearchItem]) -> None:
        self._albums = list(albums)
        self.album_list.clear()
        for album in self._albums:
            artists = join_artists(album["artistes"])
            item = QListWidgetItem(f"{album['name']}  [{artists}]")
            item.setData(Qt.ItemDataRole.UserRole, album["cid"])
            self.album_list.addItem(item)
        self.status_label.setText(f"{len(self._albums)} album(s)")

    def _on_album_selected(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        cid = current.data(Qt.ItemDataRole.UserRole)
        if cid is None:
            return
        self.status_label.setText(f"Loading album {cid}...")
        worker = AsyncWorker(lambda: fetch_album(str(cid)), self)
        self._start_worker(worker, self._on_album)

    def _on_album(self, result: tuple[AlbumInfo, AlbumDetail]) -> None:
        info, detail = result
        self._current_album = (info, detail)
        self.album_title.setText(info["name"])
        artists = join_artists(info["artistes"])
        self.album_artists.setText(artists)
        self.album_intro.setPlainText(info["intro"].strip())
        self.track_table.setRowCount(len(detail["songs"]))
        for row, song in enumerate(detail["songs"]):
            number = QTableWidgetItem(str(row + 1))
            number.setData(Qt.ItemDataRole.UserRole, song["cid"])
            title = QTableWidgetItem(song["name"])
            artists_item = QTableWidgetItem(join_artists(song["artistes"]))
            self.track_table.setItem(row, 0, number)
            self.track_table.setItem(row, 1, title)
            self.track_table.setItem(row, 2, artists_item)
        self.overall_progress.setRange(0, max(1, len(detail["songs"])))
        self.overall_progress.setValue(0)
        self.active_table.setRowCount(0)
        self.status_label.setText(f"{len(detail['songs'])} track(s)")
        self._update_download_buttons()

    # ---- downloading ------------------------------------------------------ #

    def _download_album(self) -> None:
        if self._current_album is None:
            return
        self._start_download("album", self._current_album[0]["cid"])

    def _download_song(self) -> None:
        row = self.track_table.currentRow()
        if row < 0:
            return
        item = self.track_table.item(row, 0)
        if item is None:
            return
        cid = item.data(Qt.ItemDataRole.UserRole)
        if cid is not None:
            self._start_download("song", str(cid))

    def _start_download(self, kind: Literal["album", "song"], cid: str) -> None:
        if self._download_worker is not None:
            return
        try:
            options = self._options()
        except (ValueError, TypeError) as exc:
            self._log(f"invalid options: {exc}")
            return

        if kind == "song" or self._current_album is None:
            self._track_total = 1
        else:
            self._track_total = len(self._current_album[1]["songs"])
        self._tracks_done = 0
        self.overall_progress.setRange(0, max(1, self._track_total))
        self.overall_progress.setValue(0)
        self.active_table.setRowCount(0)
        self.status_label.setText(f"Downloading {kind} {cid}...")
        self._set_download_buttons(False)

        worker = DownloadWorker(kind, cid, options, self)
        worker.progress.connect(self._on_progress)
        worker.track.connect(self._on_track)
        worker.completed.connect(self._on_download_completed)
        worker.failed.connect(self._on_download_failed)
        worker.finished.connect(worker.deleteLater)
        self._download_worker = worker
        worker.start()

    def _options(self) -> DownloadOptions:
        audio_format = cast("AudioFormat", self.format_combo.currentData())
        return DownloadOptions(
            output_dir=Path(self.output_edit.text()).expanduser(),
            audio_format=audio_format,
            concurrency=self.concurrency_spin.value(),
            force=self.force_check.isChecked(),
            embed_cover=self.cover_check.isChecked(),
            embed_lyrics=self.lyrics_check.isChecked(),
            write_lyrics=self.lyrics_check.isChecked(),
            ffmpeg=self.ffmpeg_edit.text().strip() or "ffmpeg",
        )

    def _on_progress(self, event: DownloadProgress) -> None:
        row = self._progress_row(event.cid)
        if row < 0:
            row = self.active_table.rowCount()
            self.active_table.insertRow(row)
            title = QTableWidgetItem(event.title)
            title.setData(Qt.ItemDataRole.UserRole, event.cid)
            self.active_table.setItem(row, 0, title)
            bar = QProgressBar()
            bar.setRange(0, 1)
            bar.setValue(0)
            self.active_table.setCellWidget(row, 1, bar)
        widget = self.active_table.cellWidget(row, 1)
        if not isinstance(widget, QProgressBar):
            return
        if event.total:
            widget.setRange(0, event.total)
            widget.setValue(min(event.received, event.total))
            widget.setFormat(f"{_format_bytes(event.received)} / {_format_bytes(event.total)}")
        else:
            widget.setRange(0, 0)
            widget.setFormat(_format_bytes(event.received))
        self.status_label.setText(f"Downloading {self.active_table.rowCount()} file(s)")

    def _on_track(self, result: TrackResult) -> None:
        self._tracks_done += 1
        self.overall_progress.setValue(self._tracks_done)
        self._remove_progress(result.cid)
        self.status_label.setText(f"{self._tracks_done}/{self._track_total} track(s)")
        location = f" -> {result.path}" if result.path is not None else ""
        detail = f": {result.error}" if result.error else ""
        self._log(f"[{result.status}] {result.title}{location}{detail}")
        for warning in result.warnings:
            self._log(f"warning: {warning}")

    def _on_download_completed(self, summary: DownloadSummary) -> None:
        self._log(
            f"done: {summary.downloaded} downloaded, {summary.skipped} skipped, "
            f"{summary.failed} failed -> {summary.directory}"
        )
        for warning in summary.warnings:
            self._log(f"warning: {warning}")
        self.overall_progress.setValue(self.overall_progress.maximum())
        self.active_table.setRowCount(0)
        self.status_label.setText("Done" if summary.ok else "Finished with errors")
        self._finish_download()

    def _on_download_failed(self, message: str) -> None:
        self._log(f"download failed: {message}")
        self.active_table.setRowCount(0)
        self.status_label.setText("Download failed")
        self._finish_download()

    def _finish_download(self) -> None:
        self._download_worker = None
        self._update_download_buttons()

    def _progress_row(self, cid: str) -> int:
        for row in range(self.active_table.rowCount()):
            item = self.active_table.item(row, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == cid:
                return row
        return -1

    def _remove_progress(self, cid: str) -> None:
        row = self._progress_row(cid)
        if row >= 0:
            self.active_table.removeRow(row)

    # ---- helpers ---------------------------------------------------------- #

    def _start_worker(self, worker: AsyncWorker, callback: Any) -> None:
        self._workers.add(worker)
        worker.result.connect(lambda result, w=worker: self._worker_done(w, callback, result))
        worker.failed.connect(lambda message, w=worker: self._worker_failed(w, message))
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _worker_done(self, worker: AsyncWorker, callback: Any, result: Any) -> None:
        self._workers.discard(worker)
        callback(result)

    def _worker_failed(self, worker: AsyncWorker, message: str) -> None:
        self._workers.discard(worker)
        self._log(f"request failed: {message}")
        self.status_label.setText("Request failed")

    def _browse_output(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Choose output folder", self.output_edit.text())
        if selected:
            self.output_edit.setText(selected)

    def _update_download_buttons(self) -> None:
        has_album = self._current_album is not None
        has_song = self.track_table.currentRow() >= 0
        busy = self._download_worker is not None
        self.download_album_button.setEnabled(has_album and not busy)
        self.download_song_button.setEnabled(has_song and not busy)

    def _set_download_buttons(self, enabled: bool) -> None:
        self.download_album_button.setEnabled(enabled and self._current_album is not None)
        self.download_song_button.setEnabled(enabled and self.track_table.currentRow() >= 0)

    def _log(self, message: str) -> None:
        self.log.appendPlainText(message)

    def closeEvent(self, event: QCloseEvent) -> None:
        busy = self._download_worker is not None or any(worker.isRunning() for worker in self._workers)
        if busy:
            QMessageBox.information(self, "Busy", "Wait for the running request or download to finish.")
            event.ignore()
            return
        super().closeEvent(event)


def _format_bytes(value: int) -> str:
    units = ("B", "KB", "MB", "GB")
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{value} B"
