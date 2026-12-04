"""塞壬唱片下载器：下载、打标与格式转换。

核心编排不依赖 Qt；可选的 PySide6 界面在 ``citric_msr_downloader.ui`` 中，接在
:func:`download_album` / :func:`download_song` 之上。SDK 只通过 ``citric_msr`` 的
公开接口使用，本包不反向影响 SDK。
"""

from __future__ import annotations

from .config import DEFAULT_OUTPUT_DIR, AudioFormat, DownloadOptions
from .downloader import MediaSource, SdkClient, download_album, download_song
from .models import DownloadProgress, DownloadSummary, TrackResult, TrackStatus

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_OUTPUT_DIR",
    "AudioFormat",
    "DownloadOptions",
    "DownloadProgress",
    "DownloadSummary",
    "MediaSource",
    "SdkClient",
    "TrackResult",
    "TrackStatus",
    "__version__",
    "download_album",
    "download_song",
]
