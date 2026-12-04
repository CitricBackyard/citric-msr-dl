"""真实网络测试；默认跳过，设 ``CITRIC_MSR_DOWNLOADER_LIVE=1`` 才跑。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from citric_msr import MsrClient
from mutagen.id3 import ID3

from citric_msr_downloader.config import DownloadOptions
from citric_msr_downloader.downloader import download_song
from citric_msr_downloader.media import MediaClient

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("CITRIC_MSR_DOWNLOADER_LIVE") != "1",
        reason="set CITRIC_MSR_DOWNLOADER_LIVE=1 to run live tests",
    ),
]


async def test_live_download_song(tmp_path: Path):
    options = DownloadOptions(output_dir=tmp_path, concurrency=1)

    async with MsrClient() as client, MediaClient(options) as media:
        summary = await download_song(client, media, "461187", options)

    assert summary.downloaded == 1, summary.warnings
    path = summary.results[0].path
    assert path is not None
    assert path.is_file()
    assert ID3(path)["TIT2"].text
