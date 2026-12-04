"""测试用的假 SDK 与假媒体源。"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from citric_msr.types import AlbumDetail, AlbumInfo, AlbumSong, SongDetail

from citric_msr_downloader.errors import MediaDownloadError

#: 1x1 transparent PNG, valid for ffmpeg cover inputs.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)

ALBUM_CID = "1000"
ALBUM_NAME = "Test Album"
ALBUM_ARTISTS = ("Album Artist",)


def make_album(track_count: int = 2) -> tuple[AlbumInfo, AlbumDetail]:
    info: AlbumInfo = {
        "cid": ALBUM_CID,
        "name": ALBUM_NAME,
        "intro": "test album",
        "belong": "arknights",
        "coverUrl": "https://example.com/cover.jpg",
        "coverDeUrl": "https://example.com/cover-de.jpg",
        "artistes": list(ALBUM_ARTISTS),
    }
    songs: list[AlbumSong] = [
        {"cid": f"song-{index}", "name": f"Track {index}", "artistes": ["Track Artist"]}
        for index in range(1, track_count + 1)
    ]
    detail: AlbumDetail = {
        "cid": ALBUM_CID,
        "name": ALBUM_NAME,
        "intro": "test album",
        "belong": "arknights",
        "coverUrl": info["coverUrl"],
        "coverDeUrl": info["coverDeUrl"],
        "songs": songs,
    }
    return info, detail


def make_song(
    cid: str,
    name: str,
    *,
    source_url: str,
    lyric_url: str | None = "https://example.com/lyric.lrc",
) -> SongDetail:
    return {
        "cid": cid,
        "name": name,
        "albumCid": ALBUM_CID,
        "sourceUrl": source_url,
        "lyricUrl": lyric_url,
        "mvUrl": None,
        "mvCoverUrl": None,
        "artists": ["Track Artist"],
    }


class FakeSdk:
    def __init__(
        self,
        info: AlbumInfo,
        detail: AlbumDetail,
        songs: dict[str, SongDetail],
    ) -> None:
        self.info = info
        self.detail = detail
        self.songs = songs
        self.calls: list[str] = []

    async def get_album_info(self, cid: str | int) -> AlbumInfo:
        self.calls.append(f"info:{cid}")
        return self.info

    async def get_album_detail(self, cid: str | int) -> AlbumDetail:
        self.calls.append(f"detail:{cid}")
        return self.detail

    async def get_song(self, cid: str | int) -> SongDetail:
        self.calls.append(f"song:{cid}")
        return self.songs[str(cid)]


class FakeMedia:
    def __init__(
        self,
        source: Path,
        *,
        cover: bytes = TINY_PNG,
        lyrics: str | None = "[00:01.00]line\n",
        fail_cover: bool = False,
        fail_lyrics: bool = False,
    ) -> None:
        self.source = source
        self.cover = cover
        self.lyrics = lyrics
        self.fail_cover = fail_cover
        self.fail_lyrics = fail_lyrics
        self.downloads: list[tuple[str, Path]] = []
        self.cover_calls = 0
        self.lyric_calls = 0

    async def download(self, url: str, dest: Path, *, progress: Any = None) -> int:
        self.downloads.append((url, dest))
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.source, dest)
        size = dest.stat().st_size
        if progress is not None:
            progress(size, size)
        return size

    async def fetch_bytes(self, url: str) -> bytes:
        self.cover_calls += 1
        if self.fail_cover:
            raise MediaDownloadError("cover failed", retryable=True)
        return self.cover

    async def fetch_text(self, url: str) -> str:
        self.lyric_calls += 1
        if self.fail_lyrics:
            raise MediaDownloadError("lyrics failed", retryable=True)
        if self.lyrics is None:
            raise AssertionError("unexpected lyric fetch")
        return self.lyrics


def probe_audio(path: Path) -> dict[str, Any]:
    """用 ffprobe 读取音频的 format/stream 信息。"""

    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def audio_tags(path: Path) -> dict[str, str]:
    tags = probe_audio(path).get("format", {}).get("tags", {})
    return {str(key): str(value) for key, value in tags.items()}


def has_attached_picture(path: Path) -> bool:
    streams = probe_audio(path).get("streams", [])
    return any(
        stream.get("codec_type") == "video" and stream.get("disposition", {}).get("attached_pic")
        for stream in streams
    )
