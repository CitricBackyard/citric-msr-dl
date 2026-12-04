"""下载器配置。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

__all__ = ["DEFAULT_OUTPUT_DIR", "AudioFormat", "DownloadOptions"]

AudioFormat = Literal["auto", "flac", "mp3", "copy"]

#: 默认输出到用户音乐目录下的独立文件夹。
DEFAULT_OUTPUT_DIR = Path.home() / "Music" / "Monster Siren Records"

_AUDIO_FORMATS = frozenset(get_args(AudioFormat))


@dataclass(slots=True)
class DownloadOptions:
    """一次下载任务的配置。"""

    output_dir: Path = DEFAULT_OUTPUT_DIR
    """输出根目录；每张专辑会在其下建一个子目录。"""

    audio_format: AudioFormat = "auto"
    """``auto`` 表示 WAV 转 FLAC、MP3 保持原样；``copy`` 表示完全不转码。"""

    concurrency: int = 2
    """同时下载并处理的曲目数。"""

    force: bool = False
    """目标文件已存在时是否覆盖。"""

    embed_cover: bool = True
    """是否把专辑封面写进音频标签。"""

    embed_lyrics: bool = True
    """是否把 LRC 写进音频标签。"""

    write_lyrics: bool = True
    """是否在音频旁边写一个同名 ``.lrc`` 文件。"""

    dry_run: bool = False
    """只解析并打印计划，不下载、不转码、不写文件。"""

    ffmpeg: str = "ffmpeg"
    """ffmpeg 可执行文件的名字或绝对路径。"""

    api_timeout: float = 20.0
    """SDK 单次 API 请求超时（秒）。"""

    media_timeout: float = 300.0
    """音频 / 封面 / 歌词单次下载超时（秒）。"""

    download_retries: int = 3
    """媒体下载失败的重试次数。"""

    download_backoff: float = 1.0
    """媒体下载重试的起始退避（秒），每次翻倍。"""

    def __post_init__(self) -> None:
        self.output_dir = Path(self.output_dir).expanduser()
        if self.audio_format not in _AUDIO_FORMATS:
            raise ValueError(
                f"audio_format must be one of {sorted(_AUDIO_FORMATS)}, got {self.audio_format!r}"
            )

        if isinstance(self.concurrency, bool) or not isinstance(self.concurrency, int):
            raise TypeError("concurrency must be an int")
        if self.concurrency < 1:
            raise ValueError("concurrency must be >= 1")
        if isinstance(self.download_retries, bool) or not isinstance(self.download_retries, int):
            raise TypeError("download_retries must be an int")
        if self.download_retries < 0:
            raise ValueError("download_retries must be >= 0")

        for name in ("api_timeout", "media_timeout", "download_backoff"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a number")
            if value <= 0:
                raise ValueError(f"{name} must be > 0")

        if not isinstance(self.ffmpeg, str) or not self.ffmpeg:
            raise TypeError("ffmpeg must be a non-empty string")
        for name in ("force", "embed_cover", "embed_lyrics", "write_lyrics", "dry_run"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be a bool")
