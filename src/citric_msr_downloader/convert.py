"""ffmpeg 转码。"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from .errors import ConversionError, FFmpegNotFoundError

__all__ = ["build_ffmpeg_command", "convert_audio", "ensure_ffmpeg"]

_CODEC_ARGS: dict[str, list[str]] = {
    "flac": ["-c:a", "flac", "-compression_level", "8"],
    "mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
}


def ensure_ffmpeg(ffmpeg: str) -> str:
    """返回可执行的 ffmpeg 路径，找不到时抛 :class:`FFmpegNotFoundError`。"""

    candidate = Path(ffmpeg).expanduser()
    if candidate.is_file():
        return str(candidate)
    resolved = shutil.which(ffmpeg)
    if resolved is None:
        raise FFmpegNotFoundError(
            f"ffmpeg not found ({ffmpeg!r}); install ffmpeg or pass --ffmpeg with its full path"
        )
    return resolved


def build_ffmpeg_command(
    source: Path,
    destination: Path,
    target_ext: str,
    *,
    ffmpeg: str,
) -> list[str]:
    """构造转码命令；输出格式由目标扩展名决定。"""

    target = target_ext.lower().lstrip(".")
    codec = _CODEC_ARGS.get(target)
    if codec is None:
        raise ConversionError(f"unsupported target format: {target}")

    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(source),
        "-map",
        "0:a:0",
        "-vn",
        "-map_metadata",
        "-1",
        *codec,
        str(destination),
    ]


async def convert_audio(
    source: Path,
    destination: Path,
    target_ext: str,
    *,
    ffmpeg: str = "ffmpeg",
    timeout: float = 300.0,
) -> None:
    """把 ``source`` 转成 ``destination``；失败时抛 :class:`ConversionError`。"""

    executable = ensure_ffmpeg(ffmpeg)
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = build_ffmpeg_command(source, destination, target_ext, ffmpeg=executable)

    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except TimeoutError as exc:
        process.kill()
        await process.wait()
        raise ConversionError(f"ffmpeg timed out after {timeout:.0f}s for {source.name}") from exc

    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip()
        raise ConversionError(f"ffmpeg failed for {source.name}: {detail[-800:] or 'no stderr'}")
    if not destination.is_file() or destination.stat().st_size == 0:
        raise ConversionError(f"ffmpeg produced no output for {source.name}")
