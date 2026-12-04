"""命令行入口。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from citric_msr import MsrClient, MsrConfig, MsrError
from citric_msr.types import AlbumBrief, AlbumSearchItem

from . import __version__
from .config import DEFAULT_OUTPUT_DIR, DownloadOptions
from .convert import ensure_ffmpeg
from .downloader import download_album, download_song
from .errors import DownloaderError
from .media import MediaClient
from .models import DownloadSummary

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="citric-msr-downloader",
        description="Download, tag, and convert Monster Siren music.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    albums = sub.add_parser("albums", help="list all albums")
    albums.add_argument("--json", action="store_true", help="print JSON")

    search = sub.add_parser("search", help="search albums by keyword")
    search.add_argument("keyword")
    search.add_argument("--json", action="store_true", help="print JSON")

    album = sub.add_parser("album", help="show one album and its tracks")
    album.add_argument("cid")
    album.add_argument("--json", action="store_true", help="print JSON")

    download = sub.add_parser("download", help="download an album or a single song")
    download_sub = download.add_subparsers(dest="kind", required=True)
    for kind, help_text in (("album", "download a whole album"), ("song", "download one song")):
        item = download_sub.add_parser(kind, help=help_text)
        item.add_argument("cid")
        _add_download_options(item)

    return parser


def _add_download_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"output root (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--format",
        choices=("auto", "flac", "mp3", "copy"),
        default="auto",
        help="target format; auto keeps MP3 and converts WAV to FLAC",
    )
    parser.add_argument("--concurrency", type=_positive_int, default=2, help="parallel tracks")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--no-lyrics", action="store_true", help="do not embed or save lyrics")
    parser.add_argument("--no-cover", action="store_true", help="do not embed cover art")
    parser.add_argument("--dry-run", action="store_true", help="print planned files only")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg executable")


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return parsed


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "albums":
            return asyncio.run(_run_albums(args.json))
        if args.command == "search":
            return asyncio.run(_run_search(args.keyword, args.json))
        if args.command == "album":
            return asyncio.run(_run_album(args.cid, args.json))
        if args.command == "download":
            options = _options_from_args(args)
            return asyncio.run(_run_download(args.kind, args.cid, options))
    except (MsrError, DownloaderError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    return 1  # pragma: no cover - argparse 已保证命令存在


def _options_from_args(args: argparse.Namespace) -> DownloadOptions:
    return DownloadOptions(
        output_dir=args.out,
        audio_format=args.format,
        concurrency=args.concurrency,
        force=args.force,
        embed_cover=not args.no_cover,
        embed_lyrics=not args.no_lyrics,
        write_lyrics=not args.no_lyrics,
        dry_run=args.dry_run,
        ffmpeg=args.ffmpeg,
    )


async def _run_albums(as_json: bool) -> int:
    async with MsrClient() as client:
        albums = await client.get_albums()
    if as_json:
        _print_json(albums)
    else:
        _print_albums(albums)
    return 0


async def _run_search(keyword: str, as_json: bool) -> int:
    async with MsrClient() as client:
        albums = [item async for item in client.iter_search_albums(keyword)]
    if as_json:
        _print_json(albums)
    else:
        _print_albums(albums)
    return 0


async def _run_album(cid: str, as_json: bool) -> int:
    async with MsrClient() as client:
        info = await client.get_album_info(cid)
        detail = await client.get_album_detail(cid)
    if as_json:
        _print_json({"info": info, "detail": detail})
        return 0

    artists = " / ".join(info["artistes"]) or "-"
    print(f"{info['cid']}  {info['name']}")
    print(f"artists: {artists}")
    print(f"tracks: {len(detail['songs'])}")
    for index, song in enumerate(detail["songs"], start=1):
        names = " / ".join(song["artistes"]) or "-"
        print(f"  {index:02d}  {song['cid']}  {song['name']}  [{names}]")
    return 0


async def _run_download(kind: str, cid: str, options: DownloadOptions) -> int:
    if options.audio_format != "copy":
        ensure_ffmpeg(options.ffmpeg)
    async with MsrClient(MsrConfig(timeout=options.api_timeout)) as client, MediaClient(options) as media:
        if kind == "album":
            summary = await download_album(client, media, cid, options)
        else:
            summary = await download_song(client, media, cid, options)
    _print_summary(summary)
    return 0 if summary.ok else 1


def _print_albums(albums: Iterable[AlbumBrief | AlbumSearchItem]) -> None:
    for album in albums:
        names = " / ".join(album["artistes"]) or "-"
        print(f"{album['cid']}\t{album['name']}\t[{names}]")


def _print_summary(summary: DownloadSummary) -> None:
    for index, result in enumerate(summary.results, start=1):
        location = f" -> {result.path}" if result.path is not None else ""
        detail = f": {result.error}" if result.error else ""
        print(f"[{index:02d}] {result.status:<10} {result.title}{location}{detail}")
        for warning in result.warnings:
            print(f"     warning: {warning}", file=sys.stderr)

    print(
        f"done: {summary.downloaded} downloaded, {summary.skipped} skipped, "
        f"{summary.planned} planned, {summary.failed} failed; output: {summary.directory}"
    )
    for warning in summary.warnings:
        print(f"warning: {warning}", file=sys.stderr)


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))
