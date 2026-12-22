"""A button that opens a menu of your own."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.popup import Entries, check_entries
from macintile.widget.base import (
    Context,
    Label,
    Piece,
    Widget,
    content_option,
    default_size,
    to_pieces,
)


class Menu(Widget):
    """A button that opens a menu of your own under it.

    It opens in the widget's `popup` style; None is the standard macOS menu.

    Example:
        ```python
        widget.Menu(" Start", entries=[
            Submenu("Programs", Applications("/Applications")),
            Item("Terminal", lazy.spawn("open -a Terminal")),
            Separator(),
            Item("Lock Screen", lazy.spawn("pmset displaysleepnow")),
        ])
        ```

    Args:
        text: What the button shows: a `Label` (a string, a `Text` or a
            `Picture`) or a list of them, e.g.
            `[Picture("flag.png"), " Start"]`.
        entries: The menu's lines, from `macintile.popup`: `Item`, `Submenu`,
            `Separator`, or ready-made lines made as it opens (`AppleMenu()`,
            ...); or a function returning them. An item's action may be a
            lazy command.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        text: Label | Sequence[Label] = "",
        entries: Entries = (),
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        name = type(self).__name__
        self.text = content_option(name, "text", text)
        self.entries: Entries = check_entries(name, "entries", entries)

    def pieces(self, ctx: Context) -> list[Piece]:
        return to_pieces(self.text, default_size(self))

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.show_popup(self.entries, self.popup)
