"""ffmpeg 命令构造与转码。"""

from __future__ import annotations

from pathlib import Path

import pytest
from mutagen.flac import FLAC
from mutagen.mp3 import MP3

from citric_msr_downloader.convert import build_ffmpeg_command, convert_audio, ensure_ffmpeg
from citric_msr_downloader.errors import ConversionError, FFmpegNotFoundError


def test_build_ffmpeg_command_flac():
    command = build_ffmpeg_command(Path("in.wav"), Path("out.flac"), "flac", ffmpeg="ffmpeg")

    assert "flac" in command
    assert "-compression_level" in command
    assert "-map_metadata" in command
    assert command[-1] == "out.flac"


def test_build_ffmpeg_command_mp3():
    command = build_ffmpeg_command(Path("in.wav"), Path("out.mp3"), "mp3", ffmpeg="ffmpeg")

    assert "libmp3lame" in command
    assert "320k" in command


def test_build_ffmpeg_command_rejects_unknown():
    with pytest.raises(ConversionError):
        build_ffmpeg_command(Path("in.wav"), Path("out.ogg"), "ogg", ffmpeg="ffmpeg")


def test_ensure_ffmpeg_found(ffmpeg: str):
    assert ensure_ffmpeg(ffmpeg) == ffmpeg


def test_ensure_ffmpeg_missing():
    with pytest.raises(FFmpegNotFoundError):
        ensure_ffmpeg("definitely-not-a-real-ffmpeg-binary")


async def test_convert_wav_to_flac(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "nested" / "out.flac"

    await convert_audio(tone_wav, destination, "flac", ffmpeg=ffmpeg)

    audio = FLAC(destination)
    assert audio.info.length > 0


async def test_convert_wav_to_mp3(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    destination = tmp_path / "out.mp3"

    await convert_audio(tone_wav, destination, "mp3", ffmpeg=ffmpeg)

    audio = MP3(destination)
    assert audio.info is not None
    assert audio.info.length > 0


async def test_convert_rejects_bad_input(tmp_path: Path, ffmpeg: str):
    source = tmp_path / "bad.wav"
    source.write_bytes(b"not audio")
    destination = tmp_path / "out.flac"

    with pytest.raises(ConversionError):
        await convert_audio(source, destination, "flac", ffmpeg=ffmpeg)


async def test_convert_rejects_unknown_target(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    with pytest.raises(ConversionError):
        await convert_audio(tone_wav, tmp_path / "out.ogg", "ogg", ffmpeg=ffmpeg)


@pytest.mark.usefixtures("ffmpeg")
def test_ensure_ffmpeg_from_path():
    assert ensure_ffmpeg("ffmpeg")
