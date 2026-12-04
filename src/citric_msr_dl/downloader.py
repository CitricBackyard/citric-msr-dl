"""下载、转码与打标的编排层。"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from citric_msr.types import AlbumDetail, AlbumInfo, SongDetail

from .config import DownloadOptions
from .convert import encode_audio
from .errors import DownloaderError
from .formats import source_extension, target_extension
from .media import ProgressCallback
from .metadata import CoverArt, TrackTags, guess_cover_mime
from .models import DownloadProgress, DownloadSummary, TrackResult
from .naming import album_directory, track_path

logger = logging.getLogger(__name__)

__all__ = ["MediaSource", "SdkClient", "download_album", "download_song"]


class SdkClient(Protocol):
    """编排层实际用到的 SDK 方法；``MsrClient`` 天然满足。"""

    async def get_album_info(self, cid: str | int) -> AlbumInfo: ...

    async def get_album_detail(self, cid: str | int) -> AlbumDetail: ...

    async def get_song(self, cid: str | int) -> SongDetail: ...


class MediaSource(Protocol):
    """编排层实际用到的媒体下载方法；``MediaClient`` 天然满足。"""

    async def download(
        self,
        url: str,
        dest: Path,
        *,
        progress: ProgressCallback | None = None,
    ) -> int: ...

    async def fetch_bytes(self, url: str) -> bytes: ...

    async def fetch_text(self, url: str) -> str: ...


TrackCallback = Callable[[TrackResult], None]
TrackProgress = Callable[[DownloadProgress], None]


async def download_album(
    client: SdkClient,
    media: MediaSource,
    cid: str | int,
    options: DownloadOptions,
    *,
    on_track: TrackCallback | None = None,
    on_progress: TrackProgress | None = None,
) -> DownloadSummary:
    """下载一张专辑的全部曲目。单曲失败不会中断其他曲目。"""

    info = await client.get_album_info(cid)
    detail = await client.get_album_detail(cid)
    album_cid = str(info["cid"])
    directory = album_directory(options.output_dir, info["name"])
    cover, cover_warning = await _load_cover(media, info["coverUrl"], options)
    warnings = [cover_warning] if cover_warning else []

    total = len(detail["songs"])
    if total == 0:
        warnings.append("album has no songs")
        return DownloadSummary(
            album_cid=album_cid,
            album_title=info["name"],
            directory=directory,
            results=[],
            warnings=warnings,
        )

    semaphore = asyncio.Semaphore(options.concurrency)

    async def run(track_number: int, song_cid: str) -> TrackResult:
        async with semaphore:
            result = await _download_track(
                client,
                media,
                song_cid,
                info,
                directory,
                track_number=track_number,
                track_total=total,
                options=options,
                cover=cover,
                on_progress=on_progress,
            )
        if on_track is not None:
            on_track(result)
        return result

    results = await asyncio.gather(
        *(run(index, brief["cid"]) for index, brief in enumerate(detail["songs"], start=1))
    )
    return DownloadSummary(
        album_cid=album_cid,
        album_title=info["name"],
        directory=directory,
        results=list(results),
        warnings=warnings,
    )


async def download_song(
    client: SdkClient,
    media: MediaSource,
    cid: str | int,
    options: DownloadOptions,
    *,
    on_track: TrackCallback | None = None,
    on_progress: TrackProgress | None = None,
) -> DownloadSummary:
    """下载单曲；仍会取所属专辑信息，用于专辑名、碟序与专辑艺人标签。"""

    song = await client.get_song(cid)
    album_cid = song["albumCid"]
    info = await client.get_album_info(album_cid)
    detail = await client.get_album_detail(album_cid)
    directory = album_directory(options.output_dir, info["name"])
    cover, cover_warning = await _load_cover(media, info["coverUrl"], options)
    warnings = [cover_warning] if cover_warning else []

    songs = detail["songs"]
    index = next(
        (index for index, brief in enumerate(songs, start=1) if brief["cid"] == song["cid"]),
        None,
    )
    if index is None:
        track_number = 0
        warnings.append("song not found in album track list; track number omitted")
    else:
        track_number = index
    total = len(songs)
    result = await _download_track(
        client,
        media,
        song["cid"],
        info,
        directory,
        track_number=track_number,
        track_total=total,
        options=options,
        cover=cover,
        on_progress=on_progress,
        song=song,
    )
    if on_track is not None:
        on_track(result)
    return DownloadSummary(
        album_cid=str(info["cid"]),
        album_title=info["name"],
        directory=directory,
        results=[result],
        warnings=warnings,
    )


async def _download_track(
    client: SdkClient,
    media: MediaSource,
    song_cid: str,
    album: AlbumInfo,
    directory: Path,
    *,
    track_number: int,
    track_total: int,
    options: DownloadOptions,
    cover: CoverArt | None,
    on_progress: TrackProgress | None,
    song: SongDetail | None = None,
) -> TrackResult:
    warnings: list[str] = []
    source_temp: Path | None = None
    target_temp: Path | None = None

    try:
        if song is None:
            song = await client.get_song(song_cid)
        source_ext = source_extension(song["sourceUrl"])
        target_ext = target_extension(source_ext, options.audio_format)
        target = track_path(directory, track_number, song["name"], target_ext)

        if target.exists() and not options.force:
            return TrackResult(cid=song["cid"], title=song["name"], status="skipped", path=target)
        if options.dry_run:
            return TrackResult(cid=song["cid"], title=song["name"], status="planned", path=target)

        directory.mkdir(parents=True, exist_ok=True)
        source_temp = _temp_path(target, f".source.{source_ext}")
        target_temp = _temp_path(target)

        await media.download(
            song["sourceUrl"],
            source_temp,
            progress=_progress_for(song_cid, song["name"], on_progress),
        )

        lyrics = await _load_lyrics(media, song["lyricUrl"], options, warnings)
        artists = tuple(song["artists"]) or tuple(album["artistes"]) or ("Unknown Artist",)
        embedded_cover = cover if options.embed_cover else None
        embedded_lyrics = lyrics if options.embed_lyrics else None
        if target_ext == "wav":
            if embedded_cover is not None:
                warnings.append("WAV target cannot embed cover art; use FLAC for full tags")
                embedded_cover = None
            if embedded_lyrics is not None:
                warnings.append(
                    "WAV target cannot embed lyrics; the .lrc sidecar is still written if enabled"
                )

        tags = TrackTags(
            title=song["name"],
            artists=artists,
            album=album["name"],
            album_artists=tuple(album["artistes"]),
            track_number=track_number,
            track_total=track_total,
            lyrics=embedded_lyrics,
            cover=embedded_cover,
            comment=f"Monster Siren Records cid={song['cid']}; album cid={album['cid']}",
        )
        await encode_audio(
            source_temp,
            target_temp,
            target_ext,
            tags,
            ffmpeg=options.ffmpeg,
            timeout=options.media_timeout,
        )
        os.replace(target_temp, target)

        if lyrics and options.write_lyrics:
            try:
                _write_lyrics(target, lyrics)
            except OSError as exc:
                warnings.append(f"failed to write .lrc: {exc}")

        return TrackResult(
            cid=song["cid"],
            title=song["name"],
            status="downloaded",
            path=target,
            warnings=warnings,
        )
    except Exception as exc:
        logger.debug("track %s failed: %s", song_cid, exc)
        return TrackResult(
            cid=song_cid,
            title=song["name"] if song is not None else song_cid,
            status="failed",
            error=str(exc),
            warnings=warnings,
        )
    finally:
        _cleanup(source_temp)
        _cleanup(target_temp)


async def _load_cover(
    media: MediaSource,
    url: str,
    options: DownloadOptions,
) -> tuple[CoverArt | None, str | None]:
    if options.dry_run or not options.embed_cover or not url:
        return None, None
    try:
        data = await media.fetch_bytes(url)
    except DownloaderError as exc:
        return None, f"cover download failed: {exc}"
    if not data:
        return None, "cover download returned empty data"
    return CoverArt(data=data, mime=guess_cover_mime(url, data)), None


async def _load_lyrics(
    media: MediaSource,
    url: str | None,
    options: DownloadOptions,
    warnings: list[str],
) -> str | None:
    if url is None or not (options.embed_lyrics or options.write_lyrics):
        return None
    try:
        text = await media.fetch_text(url)
    except DownloaderError as exc:
        warnings.append(f"lyrics download failed: {exc}")
        return None
    return text or None


def _progress_for(
    song_cid: str,
    title: str,
    on_progress: TrackProgress | None,
) -> ProgressCallback | None:
    if on_progress is None:
        return None

    def report(done: int, total: int | None) -> None:
        on_progress(DownloadProgress(cid=song_cid, title=title, received=done, total=total))

    return report


def _temp_path(target: Path, suffix: str | None = None) -> Path:
    token = uuid.uuid4().hex[:12]
    return target.with_name(f".{target.stem}.{token}{suffix or target.suffix}")


def _write_lyrics(target: Path, lyrics: str) -> None:
    sidecar = target.with_suffix(".lrc")
    sidecar.write_text(lyrics, encoding="utf-8", newline="")


def _cleanup(path: Path | None) -> None:
    if path is not None:
        path.unlink(missing_ok=True)
