"""CLI 解析、输出与退出码。"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import pytest
from citric_msr import MsrError
from citric_msr.types import AlbumBrief

from citric_msr_downloader import cli
from citric_msr_downloader.errors import FFmpegNotFoundError
from citric_msr_downloader.models import DownloadProgress, DownloadSummary, TrackResult


def album_brief(cid: str = "1", name: str = "Album") -> AlbumBrief:
    return {"cid": cid, "name": name, "coverUrl": "https://example.com/c.jpg", "artistes": ["Artist"]}


def test_parser_download_options(tmp_path: Path):
    args = cli.build_parser().parse_args(
        [
            "download",
            "album",
            "1000",
            "--out",
            str(tmp_path),
            "--format",
            "flac",
            "--concurrency",
            "3",
            "--force",
            "--no-lyrics",
            "--no-cover",
            "--dry-run",
            "--ffmpeg",
            "ff",
        ]
    )
    options = cli._options_from_args(args)

    assert options.output_dir == tmp_path
    assert options.audio_format == "flac"
    assert options.concurrency == 3
    assert options.force is True
    assert options.embed_lyrics is False
    assert options.write_lyrics is False
    assert options.embed_cover is False
    assert options.dry_run is True
    assert options.ffmpeg == "ff"


def test_positive_int():
    assert cli._positive_int("3") == 3
    with pytest.raises(argparse.ArgumentTypeError):
        cli._positive_int("0")
    with pytest.raises(argparse.ArgumentTypeError):
        cli._positive_int("x")


def test_print_albums(capsys):
    cli._print_albums([album_brief("1", "One"), album_brief("2", "Two")])

    output = capsys.readouterr().out
    assert "1\tOne\t[Artist]" in output
    assert "2\tTwo\t[Artist]" in output


def test_print_summary(capsys):
    summary = DownloadSummary(
        album_cid="1",
        album_title="Album",
        directory=Path("out"),
        results=[
            TrackResult("1", "One", "downloaded", Path("out/1.flac")),
            TrackResult("2", "Two", "failed", error="boom", warnings=["warn"]),
        ],
        warnings=["album warning"],
    )

    cli._print_summary(summary)

    captured = capsys.readouterr()
    assert "downloaded" in captured.out
    assert "failed" in captured.out
    assert "warning: warn" in captured.err
    assert "album warning" in captured.err


class FakeClient:
    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None

    async def get_albums(self):
        return [album_brief()]

    async def iter_search_albums(self, keyword: str):
        yield album_brief()

    async def get_album_info(self, cid):
        return {
            "cid": "1",
            "name": "Album",
            "intro": "",
            "belong": "arknights",
            "coverUrl": "",
            "coverDeUrl": "",
            "artistes": ["Artist"],
        }

    async def get_album_detail(self, cid):
        return {
            "cid": "1",
            "name": "Album",
            "intro": "",
            "belong": "arknights",
            "coverUrl": "",
            "coverDeUrl": "",
            "songs": [{"cid": "s1", "name": "Track", "artistes": ["Artist"]}],
        }


class FakeMediaClient:
    def __init__(self, options) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None


def test_main_albums_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "MsrClient", FakeClient)

    assert cli.main(["albums", "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["cid"] == "1"


def test_main_search(monkeypatch, capsys):
    monkeypatch.setattr(cli, "MsrClient", FakeClient)

    assert cli.main(["search", "album"]) == 0

    assert "Album" in capsys.readouterr().out


def test_main_album_text(monkeypatch, capsys):
    monkeypatch.setattr(cli, "MsrClient", FakeClient)

    assert cli.main(["album", "1"]) == 0

    output = capsys.readouterr().out
    assert "Album" in output
    assert "Track" in output


def test_main_album_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "MsrClient", FakeClient)

    assert cli.main(["album", "1", "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["info"]["cid"] == "1"


async def fake_download_album(client, media, cid, options, **kwargs):
    return DownloadSummary(
        album_cid="1",
        album_title="Album",
        directory=Path("out"),
        results=[TrackResult("s1", "Track", "downloaded", Path("out/1.flac"))],
    )


def test_main_download_success(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "MsrClient", FakeClient)
    monkeypatch.setattr(cli, "MediaClient", FakeMediaClient)
    monkeypatch.setattr(cli, "download_album", fake_download_album)
    monkeypatch.setattr(cli, "ensure_ffmpeg", lambda _: "ffmpeg")

    assert cli.main(["download", "album", "1", "--out", str(tmp_path)]) == 0

    assert "downloaded" in capsys.readouterr().out


def test_main_download_failure(monkeypatch, tmp_path):
    async def failing_download(client, media, cid, options, **kwargs):
        return DownloadSummary(
            album_cid="1",
            album_title="Album",
            directory=Path("out"),
            results=[TrackResult("s1", "Track", "failed", error="boom")],
        )

    monkeypatch.setattr(cli, "MsrClient", FakeClient)
    monkeypatch.setattr(cli, "MediaClient", FakeMediaClient)
    monkeypatch.setattr(cli, "download_album", failing_download)
    monkeypatch.setattr(cli, "ensure_ffmpeg", lambda _: "ffmpeg")

    assert cli.main(["download", "album", "1", "--out", str(tmp_path)]) == 1


def test_main_download_without_ffmpeg(monkeypatch, tmp_path):
    def missing(_):
        raise FFmpegNotFoundError("ffmpeg is missing")

    monkeypatch.setattr(cli, "ensure_ffmpeg", missing)

    assert cli.main(["download", "album", "1", "--out", str(tmp_path)]) == 1


def test_main_error(monkeypatch):
    class BrokenClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            raise MsrError("/api", 500, "boom")

        async def __aexit__(self, *exc_info):
            return None

    monkeypatch.setattr(cli, "MsrClient", BrokenClient)

    assert cli.main(["albums"]) == 1


def test_main_requires_command():
    with pytest.raises(SystemExit):
        cli.main([])


class _TtyBuffer(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_track_progress_renders_and_finishes(monkeypatch):
    stream = _TtyBuffer()
    monkeypatch.setattr(sys, "stderr", stream)
    progress = cli._TrackProgress(1)

    progress(DownloadProgress("song-1", "Track", 5, 10))
    progress(DownloadProgress("song-1", "Track", 10, 10))
    progress.finish(TrackResult("song-1", "Track", "downloaded"))
    progress.close()

    assert "Track" in stream.getvalue()


def test_track_progress_handles_unknown_total_and_retry(monkeypatch):
    stream = _TtyBuffer()
    monkeypatch.setattr(sys, "stderr", stream)
    progress = cli._TrackProgress(1)

    progress(DownloadProgress("song-1", "Track", 3, None))
    progress(DownloadProgress("song-1", "Track", 7, 10))
    progress(DownloadProgress("song-1", "Track", 3, 10))
    progress.finish(TrackResult("song-1", "Track", "failed"))
    progress.close()

    assert stream.getvalue()


def test_gui_missing_pyside6(monkeypatch, capsys):
    for name in list(sys.modules):
        if name.startswith("PySide6") or name.startswith("citric_msr_downloader.ui"):
            monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setitem(sys.modules, "PySide6", None)

    assert cli.main(["gui"]) == 1
    assert "PySide6 is not installed" in capsys.readouterr().err
