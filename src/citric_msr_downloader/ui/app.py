"""PySide6 应用入口。"""

from __future__ import annotations

import sys
from typing import cast

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow
from .theme import install_system_theme

__all__ = ["main"]


def main() -> int:
    app = cast(QApplication, QApplication.instance() or QApplication(sys.argv))
    install_system_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":  # pragma: no cover - module entry
    raise SystemExit(main())
