"""让 Qt 界面跟随系统深浅色的调色板。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

__all__ = ["apply_theme", "install_system_theme", "palette_for"]


def palette_for(scheme: Qt.ColorScheme) -> QPalette:
    """返回对应 color scheme 的调色板；Unknown 按浅色处理。"""

    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise RuntimeError("a QApplication is required to build a palette")
    if scheme != Qt.ColorScheme.Dark:
        return app.style().standardPalette()

    palette = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#252526",
        QPalette.ColorRole.WindowText: "#f0f0f0",
        QPalette.ColorRole.Base: "#1e1e1e",
        QPalette.ColorRole.AlternateBase: "#2d2d30",
        QPalette.ColorRole.ToolTipBase: "#2d2d30",
        QPalette.ColorRole.ToolTipText: "#f0f0f0",
        QPalette.ColorRole.Text: "#f0f0f0",
        QPalette.ColorRole.Button: "#2d2d30",
        QPalette.ColorRole.ButtonText: "#f0f0f0",
        QPalette.ColorRole.BrightText: "#ffffff",
        QPalette.ColorRole.Link: "#4da3ff",
        QPalette.ColorRole.Highlight: "#2a7fff",
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: "#9a9a9a",
        QPalette.ColorRole.Light: "#3c3c3c",
        QPalette.ColorRole.Midlight: "#333333",
        QPalette.ColorRole.Mid: "#2d2d30",
        QPalette.ColorRole.Dark: "#1e1e1e",
        QPalette.ColorRole.Shadow: "#141414",
    }
    for role, color in colors.items():
        palette.setColor(role, QColor(color))

    disabled = QPalette.ColorGroup.Disabled
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(disabled, role, QColor("#7f7f7f"))
    return palette


def apply_theme(app: QApplication, scheme: Qt.ColorScheme) -> None:
    app.setPalette(palette_for(scheme))


def install_system_theme(app: QApplication) -> None:
    """使用 Fusion 风格，并在系统深浅色变化时重新套用调色板。"""

    app.setStyle("Fusion")
    apply_theme(app, app.styleHints().colorScheme())
    app.styleHints().colorSchemeChanged.connect(lambda scheme: apply_theme(app, scheme))
