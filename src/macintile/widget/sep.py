"""A line between widgets."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Context, Piece, Widget


class Sep(Widget):
    """A vertical line between widgets, in the widget's `foreground`.

    Args:
        linewidth: Points wide.
        size_percent: How tall, in percent of the bar's height.
        padding: Points of room either side.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        *,
        linewidth: float = 1,
        size_percent: float = 80,
        padding: float = 2,
        **kwargs: Any,
    ) -> None:
        super().__init__(padding=padding, **kwargs)
        if not isinstance(linewidth, (int, float)) or linewidth < 0:
            raise ValueError(f"Sep: bad linewidth {linewidth!r}")
        if not isinstance(size_percent, (int, float)) or not (
            0 <= size_percent <= 100
        ):
            raise ValueError(f"Sep: bad size_percent {size_percent!r}")
        self.linewidth = float(linewidth)
        self.size_percent = float(size_percent)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece("", pad=self.linewidth / 2)]
