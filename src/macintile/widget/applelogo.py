"""The Apple logo, which opens the Apple menu."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Context, Piece, Widget


class AppleLogo(Widget):
    """The Apple logo; a click opens the Apple menu (About This Mac,
    System Settings, Sleep, ...) under it, as the logo in the menu bar
    does. ``text``: what it shows (U+F8FF, the logo in Apple's fonts)."""

    def __init__(self, text: str = "\uf8ff", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.text = str(text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.text)]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_apple_menu()
