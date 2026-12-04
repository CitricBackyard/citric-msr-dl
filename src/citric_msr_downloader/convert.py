"""ffmpeg 转码与标签写入。"""

from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path

from .errors import ConversionError, FFmpegNotFoundError
from .metadata import TrackTags, cover_suffix

__all__ = ["build_ffmpeg_command", "encode_audio", "ensure_ffmpeg"]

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
    tags: TrackTags,
    *,
    ffmpeg: str = "ffmpeg",
    cover_path: Path | None = None,
) -> list[str]:
    """构造一次性的转码 / 打标命令。"""

    target = target_ext.lower().lstrip(".")
    copy_audio = source.suffix.lower().lstrip(".") == target
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(source),
    ]
    if cover_path is not None:
        command.extend(["-i", str(cover_path)])

    command.extend(["-map", "0:a:0", "-map_metadata", "-1"])
    if cover_path is not None:
        command.extend(["-map", "1:v:0", "-c:v", "copy", "-disposition:v:0", "attached_pic"])

    if copy_audio:
        command.extend(["-c:a", "copy"])
    else:
        codec = _CODEC_ARGS.get(target)
        if codec is None:
            raise ConversionError(f"unsupported target format: {target}")
        command.extend(codec)

    if target == "mp3":
        command.extend(["-id3v2_version", "4"])

    command.extend(_metadata_args(tags))
    command.append(str(destination))
    return command


async def encode_audio(
    source: Path,
    destination: Path,
    target_ext: str,
    tags: TrackTags,
    *,
    ffmpeg: str = "ffmpeg",
    timeout: float = 300.0,
) -> None:
    """把 ``source`` 写成 ``destination``，同时转码并写入标签。

    ffmpeg 是外部进程，不链接进本项目；封面只在 FLAC / MP3 目标里嵌入。
    """

    executable = ensure_ffmpeg(ffmpeg)
    destination.parent.mkdir(parents=True, exist_ok=True)

    cover_path: Path | None = None
    target = target_ext.lower().lstrip(".")
    if tags.cover is not None and target in {"flac", "mp3"}:
        cover_path = destination.with_name(f".cover.{uuid.uuid4().hex[:12]}{cover_suffix(tags.cover.mime)}")
        cover_path.write_bytes(tags.cover.data)

    try:
        command = build_ffmpeg_command(
            source,
            destination,
            target,
            tags,
            ffmpeg=executable,
            cover_path=cover_path,
        )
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
    finally:
        if cover_path is not None:
            cover_path.unlink(missing_ok=True)


def _metadata_args(tags: TrackTags) -> list[str]:
    pairs: list[tuple[str, str]] = [
        ("title", tags.title),
        ("artist", " / ".join(tags.artists)),
        ("album", tags.album),
    ]
    if tags.album_artists:
        pairs.append(("album_artist", " / ".join(tags.album_artists)))
    if tags.track_number > 0:
        track = str(tags.track_number)
        if tags.track_total > 0:
            track = f"{track}/{tags.track_total}"
        pairs.append(("track", track))
    if tags.lyrics:
        pairs.append(("lyrics", tags.lyrics))
    if tags.comment:
        pairs.append(("comment", tags.comment))

    args: list[str] = []
    for key, value in pairs:
        args.extend(["-metadata", f"{key}={value}"])
    return args
