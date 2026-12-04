"""文本辅助测试。"""

from citric_msr_downloader.text import join_artists


def test_join_artists():
    assert join_artists([]) == "-"
    assert join_artists(["A"]) == "A"
    assert join_artists(["A", "B"]) == "A / B"
