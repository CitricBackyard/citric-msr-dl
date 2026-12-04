"""ffmpeg 调用与转码。"""

from __future__ import annotations

from pathlib import Path

import pytest

from citric_msr_downloader.convert import build_ffmpeg_command, encode_audio, ensure_ffmpeg
from citric_msr_downloader.errors import ConversionError, FFmpegNotFoundError
from citric_msr_downloader.metadata import TrackTags
from tests.helpers import probe_audio


def make_tags() -> TrackTags:
    return TrackTags(
        title="Title",
        artists=("Artist",),
        album="Album",
        album_artists=("Album Artist",),
        track_number=1,
        track_total=1,
    )


def test_build_ffmpeg_command_flac():
    command = build_ffmpeg_command(Path("in.wav"), Path("out.flac"), "flac", make_tags(), ffmpeg="ffmpeg")

    assert "flac" in command
    assert "-compression_level" in command
    assert "-map_metadata" in command
    assert command[-1] == "out.flac"


def test_build_ffmpeg_command_mp3():
    command = build_ffmpeg_command(Path("in.wav"), Path("out.mp3"), "mp3", make_tags(), ffmpeg="ffmpeg")

    assert "libmp3lame" in command
    assert "320k" in command


def test_build_ffmpeg_command_rejects_unknown():
    with pytest.raises(ConversionError):
        build_ffmpeg_command(Path("in.wav"), Path("out.ogg"), "ogg", make_tags(), ffmpeg="ffmpeg")


def test_ensure_ffmpeg_found(ffmpeg: str):
    assert ensure_ffmpeg(ffmpeg) == ffmpeg


def test_ensure_ffmpeg_missing():
    with pytest.raises(FFmpegNotFoundError):
        ensure_ffmpeg("definitely-not-a-real-ffmpeg-binary")


@pytest.mark.usefixtures("ffmpeg")
def test_ensure_ffmpeg_from_path():
    assert ensure_ffmpeg("ffmpeg")


async def test_encode_wav_to_flac(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "nested" / "out.flac"

    await encode_audio(tone_wav, destination, "flac", make_tags(), ffmpeg=ffmpeg)

    probe = probe_audio(destination)
    assert float(probe["format"]["duration"]) > 0


async def test_encode_wav_to_mp3(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.mp3"

    await encode_audio(tone_wav, destination, "mp3", make_tags(), ffmpeg=ffmpeg)

    probe = probe_audio(destination)
    assert float(probe["format"]["duration"]) > 0


async def test_encode_rejects_bad_input(tmp_path: Path, ffmpeg: str):
    source = tmp_path / "bad.wav"
    source.write_bytes(b"not audio")
    destination = tmp_path / "out.flac"

    with pytest.raises(ConversionError):
        await encode_audio(source, destination, "flac", make_tags(), ffmpeg=ffmpeg)


async def test_encode_rejects_unknown_target(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    with pytest.raises(ConversionError):
        await encode_audio(tone_wav, tmp_path / "out.ogg", "ogg", make_tags(), ffmpeg=ffmpeg)
