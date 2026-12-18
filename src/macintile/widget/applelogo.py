"""The Apple logo, which opens the Apple menu."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.widget.base import (
    Context,
    Label,
    Piece,
    Widget,
    content_option,
    default_size,
    to_pieces,
)


class AppleLogo(Widget):
    """The Apple logo; a click opens the Apple menu (About This Mac,
    System Settings, Sleep, ...) under it, as the logo in the menu bar
    does. ``text``: what it shows (U+F8FF, the logo in Apple's fonts): a
    ``Label`` (a string, a ``Text`` or a ``Picture``) or a list of them,
    e.g. a Start button, ``[Picture("flag.png"), " Start"]``: one
    widget, so its menu opens under the whole of it."""

    def __init__(
        self, text: Label | Sequence[Label] = "", **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.text = content_option("AppleLogo", "text", text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return to_pieces(self.text, default_size(self))

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_apple_menu()
