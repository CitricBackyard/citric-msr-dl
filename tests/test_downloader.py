"""下载编排：格式策略、跳过、失败隔离与标签。"""

from __future__ import annotations

from pathlib import Path

from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.mp3 import MP3
from mutagen.wave import WAVE

from citric_msr_downloader import downloader
from citric_msr_downloader.config import DownloadOptions
from citric_msr_downloader.downloader import download_album, download_song
from tests.conftest import TINY_PNG
from tests.helpers import ALBUM_CID, FakeMedia, FakeSdk, make_album, make_song


def make_options(tmp_path: Path, ffmpeg: str, **kwargs) -> DownloadOptions:
    values: dict = {
        "output_dir": tmp_path / "out",
        "ffmpeg": ffmpeg,
        "download_backoff": 0.001,
        "media_timeout": 30.0,
        "concurrency": 2,
    }
    values.update(kwargs)
    return DownloadOptions(**values)


def make_sdk(
    *,
    source_ext: str = ".wav",
    track_count: int = 2,
    lyric_url: str | None = "https://example.com/lyric.lrc",
) -> FakeSdk:
    info, detail = make_album(track_count)
    songs = {
        brief["cid"]: make_song(
            brief["cid"],
            brief["name"],
            source_url=f"https://example.com/{brief['cid']}{source_ext}",
            lyric_url=lyric_url,
        )
        for brief in detail["songs"]
    }
    return FakeSdk(info, detail, songs)


async def test_download_album_converts_and_tags(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    sdk = make_sdk()
    media = FakeMedia(tone_wav, cover=TINY_PNG, lyrics="[00:01.00]line\n")
    options = make_options(tmp_path, ffmpeg)

    summary = await download_album(sdk, media, ALBUM_CID, options)

    assert summary.downloaded == 2
    assert summary.failed == 0
    files = sorted((tmp_path / "out" / "Test Album").glob("*.flac"))
    assert [path.name for path in files] == ["01 Track 1.flac", "02 Track 2.flac"]

    first = FLAC(files[0])
    assert first["title"] == ["Track 1"]
    assert first["artist"] == ["Track Artist"]
    assert first["album"] == ["Test Album"]
    assert first["albumartist"] == ["Album Artist"]
    assert first["tracknumber"] == ["1"]
    assert first["tracktotal"] == ["2"]
    assert first["lyrics"][0].startswith("[00:01.00]")
    assert first.pictures[0].data == TINY_PNG

    for path in files:
        assert path.with_suffix(".lrc").is_file()


async def test_progress_and_track_callbacks(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    sdk = make_sdk()
    media = FakeMedia(tone_wav)
    progress: list[tuple[str, int, int | None]] = []
    results: list[str] = []

    await download_album(
        sdk,
        media,
        ALBUM_CID,
        make_options(tmp_path, ffmpeg),
        on_progress=lambda cid, done, total: progress.append((cid, done, total)),
        on_track=lambda result: results.append(result.cid),
    )

    assert {cid for cid, _, _ in progress} == {"song-1", "song-2"}
    assert sorted(results) == ["song-1", "song-2"]
    assert all(total is not None and done == total for _, done, total in progress)


async def test_existing_files_are_skipped(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    options = make_options(tmp_path, ffmpeg)
    await download_album(make_sdk(), FakeMedia(tone_wav), ALBUM_CID, options)

    second_media = FakeMedia(tone_wav)
    summary = await download_album(make_sdk(), second_media, ALBUM_CID, options)

    assert summary.skipped == 2
    assert summary.downloaded == 0
    assert second_media.downloads == []


async def test_force_redownloads(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    options = make_options(tmp_path, ffmpeg)
    await download_album(make_sdk(), FakeMedia(tone_wav), ALBUM_CID, options)

    media = FakeMedia(tone_wav)
    summary = await download_album(make_sdk(), media, ALBUM_CID, make_options(tmp_path, ffmpeg, force=True))

    assert summary.downloaded == 2
    assert len(media.downloads) == 2


async def test_dry_run_writes_nothing(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    media = FakeMedia(tone_wav)

    summary = await download_album(
        make_sdk(),
        media,
        ALBUM_CID,
        make_options(tmp_path, ffmpeg, dry_run=True),
    )

    assert summary.planned == 2
    assert summary.downloaded == 0
    assert not (tmp_path / "out").exists()
    assert media.downloads == []
    assert media.cover_calls == 0
    assert media.lyric_calls == 0


async def test_download_song_uses_album_track_number(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    summary = await download_song(
        make_sdk(),
        FakeMedia(tone_wav),
        "song-2",
        make_options(tmp_path, ffmpeg),
    )

    assert summary.downloaded == 1
    path = summary.results[0].path
    assert path is not None
    audio = FLAC(path)
    assert audio["tracknumber"] == ["2"]
    assert audio["tracktotal"] == ["2"]


async def test_no_cover_or_lyrics(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    media = FakeMedia(tone_wav)

    summary = await download_album(
        make_sdk(),
        media,
        ALBUM_CID,
        make_options(
            tmp_path,
            ffmpeg,
            embed_cover=False,
            embed_lyrics=False,
            write_lyrics=False,
        ),
    )

    assert summary.downloaded == 2
    assert media.cover_calls == 0
    assert media.lyric_calls == 0
    path = summary.results[0].path
    assert path is not None
    audio = FLAC(path)
    assert audio.pictures == []
    assert "lyrics" not in audio
    assert not path.with_suffix(".lrc").exists()


async def test_cover_failure_is_a_warning(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    media = FakeMedia(tone_wav, fail_cover=True)

    summary = await download_album(make_sdk(), media, ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.downloaded == 2
    assert summary.warnings
    path = summary.results[0].path
    assert path is not None
    assert FLAC(path).pictures == []


async def test_lyrics_failure_is_a_warning(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    media = FakeMedia(tone_wav, fail_lyrics=True)

    summary = await download_album(make_sdk(), media, ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.downloaded == 2
    assert summary.results[0].warnings
    path = summary.results[0].path
    assert path is not None
    assert not path.with_suffix(".lrc").exists()


async def test_missing_song_does_not_abort_other_tracks(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    sdk = make_sdk()
    sdk.songs.pop("song-1")
    media = FakeMedia(tone_wav)

    summary = await download_album(sdk, media, ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.failed == 1
    assert summary.downloaded == 1
    assert summary.ok is False


async def test_conversion_failure_marks_track_failed(tmp_path: Path, ffmpeg: str):
    bad_source = tmp_path / "bad.wav"
    bad_source.write_bytes(b"not audio")
    media = FakeMedia(bad_source)

    summary = await download_album(make_sdk(), media, ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.failed == 2
    assert summary.ok is False
    assert list((tmp_path / "out" / "Test Album").glob("*.flac")) == []


async def test_mp3_is_copied_and_tagged(tone_mp3: Path, tmp_path: Path, ffmpeg: str):
    summary = await download_album(
        make_sdk(source_ext=".mp3"),
        FakeMedia(tone_mp3),
        ALBUM_CID,
        make_options(tmp_path, ffmpeg),
    )

    assert summary.downloaded == 2
    path = summary.results[0].path
    assert path is not None
    assert path.suffix == ".mp3"
    tags = ID3(path)
    assert tags["TIT2"].text == ["Track 1"]


async def test_wav_to_mp3(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    summary = await download_album(
        make_sdk(),
        FakeMedia(tone_wav),
        ALBUM_CID,
        make_options(tmp_path, ffmpeg, audio_format="mp3"),
    )

    assert summary.downloaded == 2
    path = summary.results[0].path
    assert path is not None
    assert path.suffix == ".mp3"
    info = MP3(path).info
    assert info is not None
    assert info.length > 0


async def test_copy_keeps_wav(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    summary = await download_album(
        make_sdk(),
        FakeMedia(tone_wav),
        ALBUM_CID,
        make_options(tmp_path, ffmpeg, audio_format="copy"),
    )

    assert summary.downloaded == 2
    path = summary.results[0].path
    assert path is not None
    assert path.suffix == ".wav"
    assert WAVE(path).tags is not None


async def test_album_without_songs(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    sdk = make_sdk(track_count=0)
    summary = await download_album(sdk, FakeMedia(tone_wav), ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.results == []
    assert "album has no songs" in summary.warnings


async def test_dry_run_reports_existing_as_skipped(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    await download_album(make_sdk(), FakeMedia(tone_wav), ALBUM_CID, make_options(tmp_path, ffmpeg))

    summary = await download_album(
        make_sdk(),
        FakeMedia(tone_wav),
        ALBUM_CID,
        make_options(tmp_path, ffmpeg, dry_run=True),
    )

    assert summary.skipped == 2
    assert summary.planned == 0


async def test_download_song_missing_from_album_omits_track_number(
    tone_wav: Path, tmp_path: Path, ffmpeg: str
):
    sdk = make_sdk()
    sdk.detail["songs"] = [brief for brief in sdk.detail["songs"] if brief["cid"] != "song-2"]

    summary = await download_song(sdk, FakeMedia(tone_wav), "song-2", make_options(tmp_path, ffmpeg))

    assert summary.downloaded == 1
    assert summary.warnings
    path = summary.results[0].path
    assert path is not None
    assert path.name == "Track 2.flac"
    assert "tracknumber" not in FLAC(path)


async def test_single_song_track_callback(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    results = []

    await download_song(
        make_sdk(),
        FakeMedia(tone_wav),
        "song-2",
        make_options(tmp_path, ffmpeg),
        on_track=results.append,
    )

    assert [result.cid for result in results] == ["song-2"]


async def test_lyrics_write_failure_is_a_warning(tone_wav: Path, tmp_path: Path, ffmpeg: str, monkeypatch):
    def fail_write(target, lyrics):
        raise OSError("disk full")

    monkeypatch.setattr(downloader, "_write_lyrics", fail_write)

    summary = await download_album(make_sdk(), FakeMedia(tone_wav), ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.downloaded == 2
    assert summary.results[0].warnings


async def test_empty_cover_is_a_warning(tone_wav: Path, tmp_path: Path, ffmpeg: str):
    media = FakeMedia(tone_wav, cover=b"")

    summary = await download_album(make_sdk(), media, ALBUM_CID, make_options(tmp_path, ffmpeg))

    assert summary.downloaded == 2
    assert summary.warnings
    path = summary.results[0].path
    assert path is not None
    assert FLAC(path).pictures == []
