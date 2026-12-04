"""Optional PySide6 smoke tests; skipped when the ui extra is absent."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from citric_msr_downloader import cli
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
