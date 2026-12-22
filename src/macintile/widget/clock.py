"""The time."""

from __future__ import annotations

import time
from typing import Any

from macintile.options import check_number
from macintile.widget.base import Context, Piece, Widget


class Clock(Widget):
    """The time.

    Args:
        format: How it is written, as `strftime` writes it: `"%H:%M"`, or
            `"%a %d %b %H:%M"` for the date too.
        update_interval: Seconds between updates.
        **kwargs: The options every widget takes: see `Widget`.
    """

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
