"""下载器内部的异常层级。"""

from __future__ import annotations

__all__ = [
    "ConversionError",
    "DownloaderError",
    "FFmpegNotFoundError",
    "MediaDownloadError",
    "TaggingError",
    "UnsupportedFormatError",
]


class DownloaderError(RuntimeError):
    """下载器所有可预期失败的基类。"""


class UnsupportedFormatError(DownloaderError):
    """源文件扩展名不是当前支持的音频格式。"""


class MediaDownloadError(DownloaderError):
    """下载音频、封面或歌词失败。

    :param message: 可读的失败原因。
    :param status: HTTP 状态码；传输层失败时为 ``None``。
    :param retryable: 是否值得重试（5xx、429、连接抖动、截断）。
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        retryable: bool = False,
    ) -> None:
        self.status = status
        self.retryable = retryable
        detail = f"HTTP {status}: {message}" if status is not None else message
        super().__init__(detail)


class FFmpegNotFoundError(DownloaderError):
    """找不到可执行的 ffmpeg。"""


class ConversionError(DownloaderError):
    """ffmpeg 转码失败或没有产出有效文件。"""


class TaggingError(DownloaderError):
    """写入音频标签失败。"""
