"""媒体下载的重试、落盘与状态处理。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
from curl_cffi.requests.exceptions import RequestException

from citric_msr_downloader.config import DownloadOptions
from citric_msr_downloader.errors import MediaDownloadError
from citric_msr_downloader.media import MediaClient


class FakeResponse:
    def __init__(
        self,
        *,
        status_code: int = 200,
        chunks: list[bytes] | None = None,
        headers: dict[str, str] | None = None,
        content: bytes = b"",
        text: str = "",
        reason: str = "OK",
    ) -> None:
        self.status_code = status_code
        self._chunks = chunks or []
        self.headers = headers or {}
        self.content = content
        self.text = text
        self.reason = reason
        self.closed = False

    async def aiter_content(self):
        for chunk in self._chunks:
            yield chunk

    async def aclose(self) -> None:
        self.closed = True


class FakeSession:
    def __init__(self, responses: list[FakeResponse | BaseException]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, bool]] = []
        self.closed = False

    async def get(self, url: str, *, stream: bool = False) -> FakeResponse:
        self.calls.append((url, stream))
        item = self.responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    async def close(self) -> None:
        self.closed = True


def make_client(
    responses: list[FakeResponse | BaseException], **options: Any
) -> tuple[MediaClient, FakeSession]:
    values: dict[str, Any] = {
        "download_retries": 2,
        "download_backoff": 0.001,
        "media_timeout": 5.0,
    }
    values.update(options)
    opts = DownloadOptions(**values)
    session = FakeSession(responses)
    return MediaClient(opts, session=cast(Any, session)), session


async def test_download_writes_file_and_reports_progress(tmp_path: Path):
    response = FakeResponse(chunks=[b"abc", b"def"], headers={"Content-Length": "6"})
    client, session = make_client([response])
    progress: list[tuple[int, int | None]] = []
    dest = tmp_path / "out" / "audio.bin"

    size = await client.download(
        "https://example.com/a", dest, progress=lambda done, total: progress.append((done, total))
    )

    assert size == 6
    assert dest.read_bytes() == b"abcdef"
    assert progress[-1] == (6, 6)
    assert session.calls == [("https://example.com/a", True)]
    assert response.closed is True
    assert list(dest.parent.glob("*.part")) == []


async def test_fetch_bytes(tmp_path: Path):
    response = FakeResponse(content=b"cover")
    client, _ = make_client([response])

    assert await client.fetch_bytes("https://example.com/cover") == b"cover"


async def test_fetch_text(tmp_path: Path):
    response = FakeResponse(text="[00:01.00]line")
    client, _ = make_client([response])

    assert await client.fetch_text("https://example.com/lyric") == "[00:01.00]line"


async def test_404_is_not_retried(tmp_path: Path):
    response = FakeResponse(status_code=404, reason="Not Found")
    client, session = make_client([response])

    with pytest.raises(MediaDownloadError) as excinfo:
        await client.download("https://example.com/a", tmp_path / "a.bin")

    assert excinfo.value.status == 404
    assert excinfo.value.retryable is False
    assert session.calls == [("https://example.com/a", True)]


async def test_500_is_retried(tmp_path: Path):
    client, session = make_client(
        [
            FakeResponse(status_code=500, reason="Server Error"),
            FakeResponse(chunks=[b"ok"], headers={"Content-Length": "2"}),
        ]
    )

    await client.download("https://example.com/a", tmp_path / "a.bin")

    assert len(session.calls) == 2


async def test_truncated_download_is_retried(tmp_path: Path):
    client, session = make_client(
        [
            FakeResponse(chunks=[b"abc"], headers={"Content-Length": "10"}),
            FakeResponse(chunks=[b"abcdefghij"], headers={"Content-Length": "10"}),
        ]
    )
    dest = tmp_path / "a.bin"

    await client.download("https://example.com/a", dest)

    assert dest.read_bytes() == b"abcdefghij"
    assert len(session.calls) == 2


async def test_transport_error_is_retried(tmp_path: Path):
    client, session = make_client(
        [
            RequestException("connection reset"),
            FakeResponse(chunks=[b"ok"], headers={"Content-Length": "2"}),
        ]
    )

    await client.download("https://example.com/a", tmp_path / "a.bin")

    assert len(session.calls) == 2


async def test_retries_are_bounded(tmp_path: Path):
    client, session = make_client(
        [
            FakeResponse(status_code=500, reason="Server Error"),
            FakeResponse(status_code=500, reason="Server Error"),
        ],
        download_retries=1,
    )

    with pytest.raises(MediaDownloadError):
        await client.download("https://example.com/a", tmp_path / "a.bin")

    assert len(session.calls) == 2


async def test_failed_download_leaves_no_partial_file(tmp_path: Path):
    client, _ = make_client([FakeResponse(status_code=404, reason="Not Found")])
    dest = tmp_path / "out" / "a.bin"

    with pytest.raises(MediaDownloadError):
        await client.download("https://example.com/a", dest)

    assert dest.parent.is_dir()
    assert list(dest.parent.iterdir()) == []


async def test_aclose_closes_session():
    client, session = make_client([])

    await client.aclose()

    assert session.closed is True


async def test_fetch_bytes_retries_500():
    client, session = make_client(
        [
            FakeResponse(status_code=500, reason="Server Error"),
            FakeResponse(content=b"cover"),
        ]
    )

    assert await client.fetch_bytes("https://example.com/cover") == b"cover"
    assert len(session.calls) == 2


async def test_fetch_text_retries_transport():
    client, session = make_client(
        [
            RequestException("connection reset"),
            FakeResponse(text="[00:01.00]line"),
        ]
    )

    assert await client.fetch_text("https://example.com/lyric") == "[00:01.00]line"
    assert len(session.calls) == 2


async def test_fetch_bytes_404_is_not_retried():
    client, session = make_client([FakeResponse(status_code=404, reason="Not Found")])

    with pytest.raises(MediaDownloadError) as excinfo:
        await client.fetch_bytes("https://example.com/cover")

    assert excinfo.value.status == 404
    assert len(session.calls) == 1


async def test_invalid_content_length_is_ignored(tmp_path: Path):
    response = FakeResponse(chunks=[b"abc"], headers={"Content-Length": "not-a-number"})
    client, _ = make_client([response])
    dest = tmp_path / "a.bin"

    await client.download("https://example.com/a", dest)

    assert dest.read_bytes() == b"abc"


async def test_context_manager_closes_session():
    client, session = make_client([])

    async with client as entered:
        assert entered is client

    assert session.closed is True


async def test_download_without_content_length(tmp_path: Path):
    client, _ = make_client([FakeResponse(chunks=[b"abc"])])
    dest = tmp_path / "a.bin"

    await client.download("https://example.com/a", dest)

    assert dest.read_bytes() == b"abc"


async def test_transport_errors_are_bounded(tmp_path: Path):
    client, session = make_client([RequestException("connection reset")], download_retries=0)

    with pytest.raises(MediaDownloadError):
        await client.download("https://example.com/a", tmp_path / "a.bin")

    assert len(session.calls) == 1
