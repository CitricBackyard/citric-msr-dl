"""文件名与目录名清洗。"""

from __future__ import annotations

import re
from pathlib import Path

__all__ = ["album_directory", "sanitize_component", "track_path"]

_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_component(value: str, *, fallback: str = "untitled", max_length: int = 120) -> str:
    """把一段文本变成 Windows 与 Linux 都能接受的文件名片段。"""

    text = _INVALID_CHARS.sub("_", value).strip().rstrip(". ")
    if not text:
        text = fallback
    if text.upper() in _RESERVED_NAMES:
        text = f"_{text}"
    if len(text) > max_length:
        text = text[:max_length].rstrip(". ")
    return text or fallback


def album_directory(output_dir: Path, album_title: str) -> Path:
    """专辑目录：``输出根/专辑名``。"""

    return output_dir / sanitize_component(album_title, fallback="Unknown Album", max_length=100)


def track_path(directory: Path, track_number: int, title: str, extension: str) -> Path:
    """曲目路径：``{序号:02d} {标题}.{扩展名}``；序号为 0 时省略前缀。"""

    suffix = extension.lower().lstrip(".")
    name = sanitize_component(title, fallback="Unknown Track", max_length=120)
    if track_number > 0:
        name = f"{track_number:02d} {name}"
    return directory / f"{name}.{suffix}"
