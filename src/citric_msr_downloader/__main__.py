"""``python -m citric_msr_downloader`` 入口。"""

from __future__ import annotations

from .cli import main

raise SystemExit(main())  # pragma: no cover - 进程入口
