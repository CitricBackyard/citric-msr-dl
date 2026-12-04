"""包级元数据。"""

from __future__ import annotations

from importlib.metadata import version

import citric_msr_downloader


def test_version_matches_metadata():
    assert citric_msr_downloader.__version__ == version("citric-msr-downloader")
