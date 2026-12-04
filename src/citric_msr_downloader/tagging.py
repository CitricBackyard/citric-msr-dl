"""把曲目信息写成 FLAC / MP3 / WAV 标签。"""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from mutagen.flac import FLAC, Picture
from mutagen.id3 import (
    APIC,
    COMM,
    ID3,
    TALB,
    TIT2,
    TPE1,
    TPE2,
    TRCK,
    USLT,
    PictureType,
)
from mutagen.mp3 import MP3
from mutagen.wave import WAVE

from .errors import TaggingError

__all__ = ["CoverArt", "TrackTags", "guess_cover_mime", "tag_audio"]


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


def tag_audio(path: Path, tags: TrackTags) -> None:
    """按扩展名写标签；会先清掉旧标签，保证重复下载时结果一致。"""

    suffix = path.suffix.lower()
    try:
        if suffix == ".flac":
            _tag_flac(path, tags)
        elif suffix == ".mp3":
            _tag_mp3(path, tags)
        elif suffix == ".wav":
            _tag_wave(path, tags)
        else:
            raise TaggingError(f"unsupported tag container: {suffix or 'none'}")
    except TaggingError:
        raise
    except Exception as exc:
        raise TaggingError(f"failed to tag {path.name}: {exc}") from exc


def _tag_flac(path: Path, tags: TrackTags) -> None:
    audio = FLAC(path)
    audio.delete()
    audio.clear_pictures()

    audio["title"] = tags.title
    audio["artist"] = list(tags.artists)
    audio["album"] = tags.album
    if tags.album_artists:
        audio["albumartist"] = list(tags.album_artists)
    if tags.track_number > 0:
        audio["tracknumber"] = str(tags.track_number)
    if tags.track_total > 0:
        audio["tracktotal"] = str(tags.track_total)
    if tags.lyrics:
        audio["lyrics"] = tags.lyrics
    if tags.comment:
        audio["comment"] = tags.comment
    if tags.cover is not None:
        picture = Picture()
        picture.type = PictureType.COVER_FRONT
        picture.mime = tags.cover.mime
        picture.desc = "Cover"
        picture.data = tags.cover.data
        audio.add_picture(picture)
    audio.save()


def _tag_mp3(path: Path, tags: TrackTags) -> None:
    audio = MP3(path)
    if audio.tags is None:
        audio.add_tags()
    else:
        audio.tags.clear()
    assert audio.tags is not None
    _add_id3_frames(audio.tags, tags)
    audio.save()


def _tag_wave(path: Path, tags: TrackTags) -> None:
    audio = WAVE(path)
    if audio.tags is None:
        audio.add_tags()
    else:
        audio.tags.clear()
    assert audio.tags is not None
    _add_id3_frames(audio.tags, tags)
    audio.save()


def _add_id3_frames(id3: ID3, tags: TrackTags) -> None:
    id3.add(TIT2(encoding=3, text=tags.title))
    id3.add(TPE1(encoding=3, text=list(tags.artists)))
    id3.add(TALB(encoding=3, text=tags.album))
    if tags.album_artists:
        id3.add(TPE2(encoding=3, text=list(tags.album_artists)))
    if tags.track_number > 0:
        text = str(tags.track_number)
        if tags.track_total > 0:
            text = f"{text}/{tags.track_total}"
        id3.add(TRCK(encoding=3, text=text))
    if tags.lyrics:
        id3.add(USLT(encoding=3, lang="eng", desc="", text=tags.lyrics))
    if tags.comment:
        id3.add(COMM(encoding=3, lang="eng", desc="Comment", text=tags.comment))
    if tags.cover is not None:
        id3.add(
            APIC(
                encoding=3,
                mime=tags.cover.mime,
                type=PictureType.COVER_FRONT,
                desc="Cover",
                data=tags.cover.data,
            )
        )
