"""Qt workers that run the async downloader off the UI thread."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

from citric_msr import MsrClient, MsrConfig
from citric_msr.types import AlbumBrief, AlbumDetail, AlbumInfo, AlbumSearchItem
from PySide6.QtCore import QObject, QThread, Signal

from ..config import DownloadOptions
from ..downloader import download_album, download_song
from ..media import MediaClient
from ..models import DownloadSummary

__all__ = [
    "AsyncWorker",
    "DownloadWorker",
    "fetch_album",
    "fetch_albums",
    "search_albums",
]


class AsyncWorker(QThread):
    """Run one coroutine and emit its result or error."""

    result = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        operation: Callable[[], Coroutine[Any, Any, Any]],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._operation = operation

    def run(self) -> None:
        try:
            result = asyncio.run(self._operation())
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.result.emit(result)


class DownloadWorker(QThread):
    """Run album/song download with progress and per-track signals."""

    progress = Signal(object)
    track = Signal(object)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        kind: str,
        cid: str,
        options: DownloadOptions,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._kind = kind
        self._cid = cid
        self._options = options

    def run(self) -> None:
        try:
            summary = asyncio.run(self._run())
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.completed.emit(summary)

    async def _run(self) -> DownloadSummary:
        async with (
            MsrClient(MsrConfig(timeout=self._options.api_timeout)) as client,
            MediaClient(self._options) as media,
        ):
            if self._kind == "album":
                return await download_album(
                    client,
                    media,
                    self._cid,
                    self._options,
                    on_progress=self.progress.emit,
                    on_track=self.track.emit,
                )
            return await download_song(
                client,
                media,
                self._cid,
                self._options,
                on_progress=self.progress.emit,
                on_track=self.track.emit,
            )


async def fetch_albums() -> list[AlbumBrief]:
    async with MsrClient() as client:
        return await client.get_albums()


async def search_albums(keyword: str) -> list[AlbumSearchItem]:
    async with MsrClient() as client:
        return [album async for album in client.iter_search_albums(keyword)]


async def fetch_album(cid: str) -> tuple[AlbumInfo, AlbumDetail]:
    async with MsrClient() as client:
        info = await client.get_album_info(cid)
        detail = await client.get_album_detail(cid)
        return info, detail
