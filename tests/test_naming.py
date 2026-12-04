"""文件名与目录名清洗。"""

from __future__ import annotations

from pathlib import Path

from citric_msr_downloader.naming import album_directory, sanitize_component, track_path


def test_sanitize_replaces_invalid_characters():
    assert sanitize_component('a<b>c:d"e/f\\g|h?i*j') == "a_b_c_d_e_f_g_h_i_j"


def test_sanitize_strips_trailing_dots_and_spaces():
    assert sanitize_component("  name. . ") == "name"


def test_sanitize_empty_uses_fallback():
    assert sanitize_component("   ", fallback="unknown") == "unknown"


def test_sanitize_reserved_name():
    assert sanitize_component("CON") == "_CON"
    assert sanitize_component("lpt1") == "_lpt1"


def test_sanitize_max_length():
    result = sanitize_component("x" * 200, max_length=20)

    assert len(result) == 20


def test_album_directory():
    assert album_directory(Path("out"), "Best: Album") == Path("out") / "Best_ Album"


def test_track_path_with_number():
    result = track_path(Path("out"), 3, "Title <1>", "FLAC")

    assert result == Path("out") / "03 Title _1_.flac"


def test_track_path_without_number():
    result = track_path(Path("out"), 0, "Title", "mp3")

    assert result == Path("out") / "Title.mp3"
