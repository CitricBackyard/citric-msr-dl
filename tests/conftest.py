"""测试共用：ffmpeg 生成的小音频与假实现。"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


@pytest.fixture(scope="session")
def ffmpeg() -> str:
    if FFMPEG is None or FFPROBE is None:
        pytest.skip("ffmpeg/ffprobe is not installed")
    return FFMPEG


@pytest.fixture
def tone_wav(tmp_path: Path, ffmpeg: str) -> Path:
    path = tmp_path / "tone.wav"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.2",
            str(path),
        ],
        check=True,
    )
    return path


@pytest.fixture
def tone_mp3(tmp_path: Path, tone_wav: Path, ffmpeg: str) -> Path:
    path = tmp_path / "tone.mp3"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(tone_wav),
            "-c:a",
            "libmp3lame",
            str(path),
        ],
        check=True,
    )
    return path


@pytest.fixture
def tone_flac(tmp_path: Path, tone_wav: Path, ffmpeg: str) -> Path:
    path = tmp_path / "tone.flac"
    subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(tone_wav), "-c:a", "flac", str(path)],
        check=True,
    )
    return path
