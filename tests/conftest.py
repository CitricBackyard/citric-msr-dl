"""测试共用：ffmpeg 生成的小音频与假实现。"""

from __future__ import annotations

import base64
import shutil
import subprocess
from pathlib import Path

import pytest

FFMPEG = shutil.which("ffmpeg")

#: 1x1 透明 PNG，用来测试封面嵌入。
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


@pytest.fixture(scope="session")
def ffmpeg() -> str:
    if FFMPEG is None:
        pytest.skip("ffmpeg is not installed")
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
