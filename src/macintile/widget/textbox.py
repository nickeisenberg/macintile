"""Fixed text."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Context, Piece, Widget


class TextBox(Widget):
    """Fixed text. Give it a ``mouse_callbacks`` to make it a button."""

    def __init__(self, text: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.text = str(text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.text)] if self.text else []
