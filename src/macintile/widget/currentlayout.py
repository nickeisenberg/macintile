"""The layout of the group on the bar's screen."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Context, Piece, Widget, check_format


class CurrentLayout(Widget):
    """The name of the layout of the group on this bar's screen.

    A left click switches to the next layout, a right click to the previous
    one.

    Args:
        fmt: What it shows: `"{}"` is the name, as in qtile.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(self, *, fmt: str = "{}", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.fmt = check_format("CurrentLayout", "fmt", fmt, name="columns")

    def pieces(self, ctx: Context) -> list[Piece]:
        group = ctx.screen.group
        if group is None:
            return []
        name = group.layout.name
        return [Piece(self.fmt.format(name, name=name))]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        group = ctx.screen.group
        if group is None:
            return
        if button == 1:
            group.next_layout()
        elif button == 3:
            group.prev_layout()
