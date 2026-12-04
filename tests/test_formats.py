"""源格式识别与目标格式策略。"""

from __future__ import annotations

import pytest

from citric_msr_downloader.errors import UnsupportedFormatError
from citric_msr_downloader.formats import needs_conversion, source_extension, target_extension


def test_source_extension_from_url():
    assert source_extension("https://example.com/a/b/c.wav?token=1") == "wav"
    assert source_extension("https://example.com/a/b/c.MP3") == "mp3"


def test_source_extension_rejects_unknown():
    with pytest.raises(UnsupportedFormatError):
        source_extension("https://example.com/a.ogg")
    with pytest.raises(UnsupportedFormatError):
        source_extension("https://example.com/no-ext")


def test_target_extension_auto():
    assert target_extension("wav", "auto") == "flac"
    assert target_extension("mp3", "auto") == "mp3"


def test_target_extension_forced():
    assert target_extension("wav", "mp3") == "mp3"
    assert target_extension("mp3", "flac") == "flac"
    assert target_extension("wav", "copy") == "wav"


def test_needs_conversion():
    assert needs_conversion("wav", "flac") is True
    assert needs_conversion("mp3", "mp3") is False
