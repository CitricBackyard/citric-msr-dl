"""FLAC / MP3 / WAV 标签写入。"""

from __future__ import annotations

from pathlib import Path

import pytest
from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.wave import WAVE

from citric_msr_downloader.errors import TaggingError
from citric_msr_downloader.tagging import CoverArt, TrackTags, guess_cover_mime, tag_audio
from tests.conftest import TINY_PNG


def make_tags(*, with_cover: bool = True, title: str = "Title") -> TrackTags:
    return TrackTags(
        title=title,
        artists=("Artist A", "Artist B"),
        album="Album",
        album_artists=("Album Artist",),
        track_number=2,
        track_total=5,
        lyrics="[00:01.00]hello\n",
        cover=CoverArt(data=TINY_PNG, mime="image/png") if with_cover else None,
        comment="Monster Siren cid=song-1",
    )


def test_tag_flac(tone_flac: Path):
    tag_audio(tone_flac, make_tags())

    audio = FLAC(tone_flac)
    assert audio["title"] == ["Title"]
    assert audio["artist"] == ["Artist A", "Artist B"]
    assert audio["album"] == ["Album"]
    assert audio["albumartist"] == ["Album Artist"]
    assert audio["tracknumber"] == ["2"]
    assert audio["tracktotal"] == ["5"]
    assert audio["lyrics"][0].startswith("[00:01.00]")
    assert audio["comment"] == ["Monster Siren cid=song-1"]
    assert len(audio.pictures) == 1
    assert audio.pictures[0].data == TINY_PNG


def test_tag_mp3(tone_mp3: Path):
    tag_audio(tone_mp3, make_tags())

    tags = ID3(tone_mp3)
    assert tags["TIT2"].text == ["Title"]
    assert list(tags["TPE1"].text) == ["Artist A", "Artist B"]
    assert tags["TALB"].text == ["Album"]
    assert tags["TPE2"].text == ["Album Artist"]
    assert tags["TRCK"].text == ["2/5"]
    assert tags["USLT::eng"].text.startswith("[00:01.00]")
    assert tags["COMM:Comment:eng"].text == ["Monster Siren cid=song-1"]
    assert tags.getall("APIC")[0].data == TINY_PNG


def test_tag_wav(tone_wav: Path):
    tag_audio(tone_wav, make_tags())

    audio = WAVE(tone_wav)
    assert audio.tags is not None
    assert audio.tags["TIT2"].text == ["Title"]
    assert audio.tags.getall("APIC")[0].data == TINY_PNG


def test_retag_replaces_old_values(tone_flac: Path):
    tag_audio(tone_flac, make_tags(title="Old"))
    tag_audio(tone_flac, make_tags(title="New"))

    audio = FLAC(tone_flac)
    assert audio["title"] == ["New"]
    assert len(audio.pictures) == 1


def test_tag_without_cover_or_lyrics(tone_flac: Path):
    tags = TrackTags(
        title="Title",
        artists=("Artist",),
        album="Album",
        album_artists=(),
        track_number=0,
        track_total=0,
    )
    tag_audio(tone_flac, tags)

    audio = FLAC(tone_flac)
    assert audio.pictures == []
    assert "lyrics" not in audio


def test_unsupported_container(tmp_path: Path):
    path = tmp_path / "audio.ogg"
    path.write_bytes(b"not audio")

    with pytest.raises(TaggingError):
        tag_audio(path, make_tags())


def test_invalid_flac_raises_tagging_error(tmp_path: Path):
    path = tmp_path / "broken.flac"
    path.write_bytes(b"not a flac")

    with pytest.raises(TaggingError):
        tag_audio(path, make_tags())


def test_guess_cover_mime():
    assert guess_cover_mime("https://example.com/a.jpg") == "image/jpeg"
    assert guess_cover_mime("https://example.com/a.png") == "image/png"
    assert guess_cover_mime("https://example.com/a.unknown") == "image/jpeg"


def test_guess_cover_mime_from_data():
    assert guess_cover_mime("https://example.com/x", b"\xff\xd8\xffrest") == "image/jpeg"
    assert guess_cover_mime("https://example.com/x", TINY_PNG) == "image/png"
    assert guess_cover_mime("https://example.com/x", b"GIF89a") == "image/gif"
    assert guess_cover_mime("https://example.com/x", b"RIFF0000WEBP") == "image/webp"


def test_retag_mp3_replaces_old_tags(tone_mp3: Path):
    tag_audio(tone_mp3, make_tags(title="Old"))
    tag_audio(tone_mp3, make_tags(title="New"))

    tags = ID3(tone_mp3)
    assert tags["TIT2"].text == ["New"]
    assert len(tags.getall("APIC")) == 1


def test_retag_wav_replaces_old_tags(tone_wav: Path):
    tag_audio(tone_wav, make_tags(title="Old"))
    tag_audio(tone_wav, make_tags(title="New"))

    audio = WAVE(tone_wav)
    assert audio.tags is not None
    assert audio.tags["TIT2"].text == ["New"]
    assert len(audio.tags.getall("APIC")) == 1
