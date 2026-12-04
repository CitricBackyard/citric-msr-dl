"""下载任务的结果模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

__all__ = ["DownloadProgress", "DownloadSummary", "TrackResult", "TrackStatus"]

TrackStatus = Literal["downloaded", "skipped", "failed", "planned"]


@dataclass(frozen=True, slots=True)
class DownloadProgress:
    """一次媒体下载的进度事件。"""

    cid: str
    title: str
    received: int
    total: int | None


@dataclass(slots=True)
class TrackResult:
    """一首歌的处理结果。"""

    cid: str
    title: str
    status: TrackStatus
    path: Path | None = None
    error: str | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DownloadSummary:
    """一次下载任务（整张专辑或单曲）的汇总。"""

    album_cid: str
    album_title: str
    directory: Path
    results: list[TrackResult]
    warnings: list[str] = field(default_factory=list)

    @property
    def downloaded(self) -> int:
        return sum(1 for result in self.results if result.status == "downloaded")

    @property
    def skipped(self) -> int:
        return sum(1 for result in self.results if result.status == "skipped")

    @property
    def planned(self) -> int:
        return sum(1 for result in self.results if result.status == "planned")

    @property
    def failed(self) -> int:
        return sum(1 for result in self.results if result.status == "failed")

    @property
    def ok(self) -> bool:
        """没有失败项就算成功；跳过和 dry-run 计划都算正常。"""

        return self.failed == 0
