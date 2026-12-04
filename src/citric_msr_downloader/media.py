"""音频、封面与歌词的 HTTP 下载。"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

from curl_cffi import requests as cffi_requests
from curl_cffi.requests.exceptions import RequestException

from .config import DownloadOptions
from .errors import MediaDownloadError

if TYPE_CHECKING:
    from curl_cffi.requests import AsyncSession, Response

logger = logging.getLogger(__name__)

__all__ = ["MediaClient", "ProgressCallback"]

ProgressCallback = Callable[[int, int | None], None]


class MediaClient:
    """带重试的媒体下载器。

    只负责把 URL 落成文件 / 字节 / 文本，不关心歌曲元数据；标签与转码在别处完成。
    """

    def __init__(
        self,
        options: DownloadOptions,
        *,
        session: AsyncSession | None = None,
    ) -> None:
        self._options = options
        self._session = (
            session
            if session is not None
            else cffi_requests.AsyncSession(
                timeout=options.media_timeout,
                impersonate="chrome",
            )
        )

    async def __aenter__(self) -> MediaClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        try:
            await self._session.close()
        except Exception as exc:  # pragma: no cover - 关闭失败不该盖住真正的错误
            logger.debug("failed to close the media session: %s", exc)

    async def download(
        self,
        url: str,
        dest: Path,
        *,
        progress: ProgressCallback | None = None,
    ) -> int:
        """把 ``url`` 下载到 ``dest``，返回字节数。

        先写同目录的隐藏临时文件，完整写完再 ``os.replace``，不会留下半截目标文件。
        """

        dest.parent.mkdir(parents=True, exist_ok=True)
        temp = dest.with_name(f".{dest.name}.part")

        async def attempt() -> int:
            response: Response | None = None
            try:
                response = await self._get(url, stream=True)
                total = _content_length(response)
                done = 0
                with temp.open("wb") as handle:
                    async for chunk in response.aiter_content():
                        handle.write(chunk)
                        done += len(chunk)
                        if progress is not None:
                            progress(done, total)
                if total is not None and done != total:
                    raise MediaDownloadError(
                        f"truncated download for {url}: {done} of {total} bytes",
                        retryable=True,
                    )
                os.replace(temp, dest)
                return done
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
            finally:
                if response is not None:
                    await _safe_close(response)

        return await self._with_retries(attempt, description=url)

    async def fetch_bytes(self, url: str) -> bytes:
        """下载一个小资源（封面）到内存。"""

        async def attempt() -> bytes:
            response: Response | None = None
            try:
                response = await self._get(url, stream=False)
                return bytes(response.content)
            finally:
                if response is not None:
                    await _safe_close(response)

        return await self._with_retries(attempt, description=url)

    async def fetch_text(self, url: str) -> str:
        """下载一个小文本资源（LRC）。"""

        async def attempt() -> str:
            response: Response | None = None
            try:
                response = await self._get(url, stream=False)
                return response.text
            finally:
                if response is not None:
                    await _safe_close(response)

        return await self._with_retries(attempt, description=url)

    async def _with_retries[T](
        self,
        operation: Callable[[], Awaitable[T]],
        *,
        description: str,
    ) -> T:
        attempts = self._options.download_retries + 1
        for attempt in range(attempts):
            try:
                return await operation()
            except (RequestException, MediaDownloadError) as exc:
                error = _as_media_error(exc)
                if not error.retryable or attempt + 1 >= attempts:
                    if error is not exc:
                        raise error from exc
                    raise error from None
                delay = self._options.download_backoff * (2**attempt)
                logger.debug(
                    "download failed (attempt %d), retrying in %.1fs: %s",
                    attempt + 1,
                    delay,
                    description,
                )
                await asyncio.sleep(delay)

        raise AssertionError("unreachable")  # pragma: no cover

    async def _get(self, url: str, *, stream: bool) -> Response:
        try:
            response = await self._session.get(url, stream=stream)
        except RequestException as exc:
            raise MediaDownloadError(str(exc), retryable=True) from exc

        if response.status_code == 200:
            return response

        retryable = response.status_code >= 500 or response.status_code == 429
        await _safe_close(response)
        raise MediaDownloadError(
            response.reason or "unexpected status",
            status=response.status_code,
            retryable=retryable,
        )


def _as_media_error(error: RequestException | MediaDownloadError) -> MediaDownloadError:
    if isinstance(error, MediaDownloadError):
        return error
    return MediaDownloadError(str(error), retryable=True)


def _content_length(response: Response) -> int | None:
    raw = response.headers.get("Content-Length") or response.headers.get("content-length")
    if raw is None:
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


async def _safe_close(response: Response) -> None:
    try:
        await response.aclose()
    except Exception as exc:  # pragma: no cover - 关闭失败不该盖住真正的错误
        logger.debug("failed to close media response: %s", exc)
