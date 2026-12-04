"""文本格式化辅助。"""

from __future__ import annotations

from collections.abc import Sequence

__all__ = ["join_artists"]


def join_artists(artists: Sequence[str]) -> str:
    """把艺人列表拼成 CLI/GUI 共用的显示文本。"""

    return " / ".join(artists) or "-"
