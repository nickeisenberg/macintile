"""The time."""

from __future__ import annotations

import time
from typing import Any

from macintile.options import check_number
from macintile.widget.base import Context, Piece, Widget


class Clock(Widget):
    """The time, as ``strftime`` writes ``format``: ``"%H:%M"`` by
    default, ``"%a %d %b %H:%M"`` for the date too."""

    def __init__(
        self,
        *,
        format: str = "%H:%M",
        update_interval: float = 1.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not isinstance(format, str):
            raise ValueError(f"Clock: format must be a string: {format!r}")
        self.format = format
        check_number("Clock", "update_interval", update_interval)
        self.update_interval = update_interval

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(time.strftime(self.format))]
