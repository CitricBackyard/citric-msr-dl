"""源格式识别与目标格式决策。"""

from __future__ import annotations

from pathlib import PurePosixPath
from urllib.parse import urlsplit

from .config import AudioFormat
from .errors import UnsupportedFormatError

__all__ = [
    "SUPPORTED_SOURCE_EXTENSIONS",
    "needs_conversion",
    "source_extension",
    "target_extension",
]

#: 当前站点实际返回的音频格式。
SUPPORTED_SOURCE_EXTENSIONS = frozenset({"wav", "mp3"})


def source_extension(url: str) -> str:
    """从音频 URL 的路径部分取扩展名（不带点）。"""

    path = urlsplit(url).path
    suffix = PurePosixPath(path).suffix.lower().lstrip(".")
    if suffix not in SUPPORTED_SOURCE_EXTENSIONS:
        raise UnsupportedFormatError(f"unsupported audio source format: {suffix or 'none'} ({url})")
    return suffix


def target_extension(source_ext: str, audio_format: AudioFormat) -> str:
    """按策略决定最终扩展名。

    - ``auto``：WAV 转 FLAC，MP3（以及其他已支持格式）保持原样。
    - ``copy``：完全保持源扩展名。
    - ``flac`` / ``mp3``：强制转成对应格式。
    """

    if audio_format == "copy":
        return source_ext
    if audio_format == "auto":
        return "flac" if source_ext == "wav" else source_ext
    return audio_format


def needs_conversion(source_ext: str, target_ext: str) -> bool:
    return source_ext != target_ext
