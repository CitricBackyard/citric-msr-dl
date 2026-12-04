"""ffmpeg 标签与封面写入。"""

from __future__ import annotations

from pathlib import Path

import pytest

from citric_msr_downloader.convert import build_ffmpeg_command, encode_audio
from citric_msr_downloader.errors import ConversionError
from citric_msr_downloader.metadata import CoverArt, TrackTags, cover_suffix, guess_cover_mime
from tests.helpers import TINY_PNG, audio_tags, has_attached_picture


def make_tags(*, with_cover: bool = True, with_lyrics: bool = True) -> TrackTags:
    return TrackTags(
        title="Title",
        artists=("Artist A", "Artist B"),
        album="Album",
        album_artists=("Album Artist",),
        track_number=2,
        track_total=5,
        lyrics="[00:01.00]hello\n" if with_lyrics else None,
        cover=CoverArt(data=TINY_PNG, mime="image/png") if with_cover else None,
        comment="Monster Siren Records cid=song-1",
    )


async def test_encode_flac_writes_tags_cover_and_lyrics(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.flac"

    await encode_audio(tone_wav, destination, "flac", make_tags(), ffmpeg=ffmpeg)

    tags = audio_tags(destination)
    assert tags["title"] == "Title"
    assert tags["artist"] == "Artist A / Artist B"
    assert tags["album"] == "Album"
    assert tags["album_artist"] == "Album Artist"
    assert tags["track"] == "2/5"
    assert tags["lyrics"].startswith("[00:01.00]")
    assert tags["comment"] == "Monster Siren Records cid=song-1"
    assert has_attached_picture(destination) is True


async def test_encode_mp3_writes_tags_and_cover(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.mp3"

    await encode_audio(tone_wav, destination, "mp3", make_tags(), ffmpeg=ffmpeg)

    tags = audio_tags(destination)
    assert tags["title"] == "Title"
    assert tags["album_artist"] == "Album Artist"
    assert tags["track"] == "2/5"
    assert has_attached_picture(destination) is True


async def test_encode_wav_keeps_limited_tags(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.wav"

    await encode_audio(tone_wav, destination, "wav", make_tags(), ffmpeg=ffmpeg)

    tags = audio_tags(destination)
    assert tags["title"] == "Title"
    assert tags["artist"] == "Artist A / Artist B"
    assert tags["track"] == "2/5"
    # WAV 的 RIFF/INFO 不支持封面与歌词。
    assert "lyrics" not in tags
    assert has_attached_picture(destination) is False


async def test_encode_without_cover_or_lyrics(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.flac"

    await encode_audio(
        tone_wav,
        destination,
        "flac",
        make_tags(with_cover=False, with_lyrics=False),
        ffmpeg=ffmpeg,
    )

    tags = audio_tags(destination)
    assert "lyrics" not in tags
    assert has_attached_picture(destination) is False


async def test_encode_replaces_existing_tags(tone_flac: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.flac"
    await encode_audio(tone_flac, destination, "flac", make_tags(), ffmpeg=ffmpeg)
    await encode_audio(destination, destination.with_suffix(".new.flac"), "flac", make_tags(), ffmpeg=ffmpeg)

    tags = audio_tags(destination.with_suffix(".new.flac"))
    assert tags["title"] == "Title"


def test_build_command_includes_metadata_and_cover(tmp_path: Path):
    cover = tmp_path / "cover.png"
    cover.write_bytes(TINY_PNG)

    command = build_ffmpeg_command(
        Path("in.wav"),
        Path("out.flac"),
        "flac",
        make_tags(),
        ffmpeg="ffmpeg",
        cover_path=cover,
    )

    assert "flac" in command
    assert "-metadata" in command
    assert "title=Title" in command
    assert "-disposition:v:0" in command
    assert "attached_pic" in command


def test_build_command_rejects_unknown_target():
    with pytest.raises(ConversionError):
        build_ffmpeg_command(Path("in.wav"), Path("out.ogg"), "ogg", make_tags(), ffmpeg="ffmpeg")


def test_guess_cover_mime():
    assert guess_cover_mime("https://example.com/a.jpg") == "image/jpeg"
    assert guess_cover_mime("https://example.com/a.png") == "image/png"
    assert guess_cover_mime("https://example.com/a.unknown") == "image/jpeg"


def test_guess_cover_mime_from_data():
    assert guess_cover_mime("https://example.com/x", b"\xff\xd8\xffrest") == "image/jpeg"
    assert guess_cover_mime("https://example.com/x", TINY_PNG) == "image/png"
    assert guess_cover_mime("https://example.com/x", b"GIF89a") == "image/gif"
    assert guess_cover_mime("https://example.com/x", b"RIFF0000WEBP") == "image/webp"


def test_cover_suffix():
    assert cover_suffix("image/png") == ".png"
    assert cover_suffix("image/jpeg") == ".jpg"
    assert cover_suffix("image/webp") == ".webp"
    assert cover_suffix("application/octet-stream") == ".jpg"
