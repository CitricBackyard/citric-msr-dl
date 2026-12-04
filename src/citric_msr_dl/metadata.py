"""标签模型与封面格式辅助。

实际写标签由 ffmpeg 完成，这里不依赖任何 GPL 音频标签库。
"""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from urllib.parse import urlsplit

__all__ = ["CoverArt", "TrackTags", "cover_suffix", "guess_cover_mime"]


@dataclass(frozen=True, slots=True)
class CoverArt:
    data: bytes
    mime: str


@dataclass(frozen=True, slots=True)
class TrackTags:
    title: str
    artists: tuple[str, ...]
    album: str
    album_artists: tuple[str, ...]
    track_number: int
    track_total: int
    lyrics: str | None = None
    cover: CoverArt | None = None
    comment: str = ""


def guess_cover_mime(url: str, data: bytes | None = None) -> str:
    """优先按文件头识别封面 MIME，其次看 URL 后缀，最后退回 JPEG。"""

    if data:
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if data.startswith(b"GIF8"):
            return "image/gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
    path = urlsplit(url).path
    mime, _ = mimetypes.guess_type(path)
    return mime or "image/jpeg"


def cover_suffix(mime: str) -> str:
    """给 ffmpeg 的封面输入文件挑一个扩展名。"""

    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
    }.get(mime, ".jpg")
