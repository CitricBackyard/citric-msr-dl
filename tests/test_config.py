"""配置校验。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from citric_msr_downloader.config import DEFAULT_OUTPUT_DIR, DownloadOptions


def options_with(**kwargs: Any) -> DownloadOptions:
    return DownloadOptions(**kwargs)


def test_defaults():
    options = DownloadOptions()

    assert options.output_dir == DEFAULT_OUTPUT_DIR
    assert options.audio_format == "auto"
    assert options.concurrency == 2
    assert options.embed_cover is True
    assert options.embed_lyrics is True
    assert options.write_lyrics is True


def test_output_dir_accepts_string_and_expands_user():
    options = DownloadOptions(output_dir="~/music")  # ty: ignore[invalid-argument-type]

    assert options.output_dir == Path("~/music").expanduser()


def test_invalid_audio_format():
    with pytest.raises(ValueError):
        options_with(audio_format="ogg")


@pytest.mark.parametrize("value", [0, -1])
def test_invalid_concurrency(value):
    with pytest.raises(ValueError):
        options_with(concurrency=value)


def test_concurrency_type():
    with pytest.raises(TypeError):
        options_with(concurrency=True)


def test_invalid_retries():
    with pytest.raises(ValueError):
        options_with(download_retries=-1)
    with pytest.raises(TypeError):
        options_with(download_retries=True)


@pytest.mark.parametrize("name", ["api_timeout", "media_timeout", "download_backoff"])
def test_invalid_numbers(name):
    with pytest.raises(ValueError):
        options_with(**{name: 0})
    with pytest.raises(TypeError):
        options_with(**{name: True})


def test_ffmpeg_must_be_non_empty():
    with pytest.raises(TypeError):
        options_with(ffmpeg="")


def test_boolean_flags():
    with pytest.raises(TypeError):
        options_with(force=1)


def test_output_dir_must_be_path_like():
    with pytest.raises(TypeError):
        options_with(output_dir=123)
