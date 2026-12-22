"""The focused window's title."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Context, Piece, Widget, check_format


class WindowName(Widget):
    """The title of the focused window of the group on this bar's screen.

    It takes the bar's free room, and is cut short with "…" to fit.

    Args:
        fmt: What it shows: `"{}"` or `{name}` is the title, `{app}` the app's
            name.
        empty_text: Shown when the group has no window.
        for_current_screen: Show the focused screen's window on every bar.
        **kwargs: The options every widget takes: see `Widget`.
    """

    stretch = True
    update_interval = 1.0  # titles change without telling us

    def __init__(
        self,
        *,
        fmt: str = "{}",
        empty_text: str = "",
        for_current_screen: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.fmt = check_format(
            "WindowName", "fmt", fmt, name="title", app="App"
        )
        self.empty_text = empty_text
        self.for_current_screen = for_current_screen

    def pieces(self, ctx: Context) -> list[Piece]:
        screen = ctx.focused_screen if self.for_current_screen else ctx.screen
        group = screen.group if screen is not None else None
        win = group.current_window if group is not None else None
        if win is None:
            return [Piece(self.empty_text)] if self.empty_text else []
        name = win.name
        return [Piece(self.fmt.format(name, name=name, app=win.app))]
