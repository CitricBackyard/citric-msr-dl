"""可选的 PySide6 冒烟测试；缺少 ui extra 时跳过。"""

from __future__ import annotations

import os
from typing import cast

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from citric_msr_downloader import cli
from citric_msr_downloader.models import DownloadProgress, TrackResult
from citric_msr_downloader.ui.main_window import MainWindow


def test_main_window_constructs_offline():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(auto_load=False)

    assert window.windowTitle() == "Citric MSR Downloader"
    assert window.download_album_button.isEnabled() is False
    assert window.download_song_button.isEnabled() is False

    window.close()
    app.processEvents()


def test_gui_command_delegates(monkeypatch):
    import citric_msr_downloader.ui.app as ui_app

    monkeypatch.setattr(ui_app, "main", lambda: 0)

    assert cli.main(["gui"]) == 0


def test_active_progress_rows_follow_concurrent_tracks():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(auto_load=False)

    window._on_progress(DownloadProgress("song-1", "First", 5, 10))
    window._on_progress(DownloadProgress("song-2", "Second", 2, 4))
    assert window.active_table.rowCount() == 2

    window._on_track(TrackResult("song-1", "First", "downloaded"))
    assert window.active_table.rowCount() == 1
    item = window.active_table.item(0, 0)
    assert item is not None
    assert item.text() == "Second"

    window.close()
    app.processEvents()


def test_album_intro_stays_scrollable_and_fixed_height():
    app = QApplication.instance() or QApplication([])
    window = MainWindow(auto_load=False)
    window.show()

    assert window.album_intro.isReadOnly()
    window.album_intro.setPlainText("\n".join(f"line {index}" for index in range(200)))
    app.processEvents()

    assert window.album_intro.height() == 84
    assert window.album_intro.verticalScrollBar().maximum() > 0

    window.close()
    app.processEvents()


def test_system_theme_switches_palette():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPalette

    from citric_msr_downloader.ui.theme import install_system_theme

    app = cast(QApplication, QApplication.instance() or QApplication([]))
    install_system_theme(app)
    hints = app.styleHints()

    hints.colorSchemeChanged.emit(Qt.ColorScheme.Dark)
    assert app.palette().color(QPalette.ColorRole.Window).name() == "#252526"

    hints.colorSchemeChanged.emit(Qt.ColorScheme.Light)
    assert app.palette().color(QPalette.ColorRole.Window).name() == "#efefef"
