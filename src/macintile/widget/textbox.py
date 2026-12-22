"""Fixed text."""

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


class TextBox(Widget):
    """Fixed text; give it `mouse_callbacks` to make a button.

    Args:
        text: What it shows: a `Label` (a string, a `Text` or a `Picture`) or
            a list of them.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self, text: Label | Sequence[Label] = "", **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.text = content_option("TextBox", "text", text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return to_pieces(self.text, default_size(self))
