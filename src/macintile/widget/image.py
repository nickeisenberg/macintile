"""A picture: an image file, an app's own icon or an SF Symbol."""

from __future__ import annotations

import math
from typing import Any

from macintile import paths
from macintile.widget.base import Context, Icon, Piece, Widget, default_size


def size_option(widget: str, option: str, value: object) -> float | None:
    """A picture's size option (None: not set), checked as the config loads."""
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(
            f"{widget}: {option} must be a positive number: {value!r}"
        )
    return float(value)


class Image(Widget):
    """A picture, as qtile's `Image`; with `mouse_callbacks`, a button.

    Exactly one of `filename`, `app` and `symbol` is given.

    Example:
        A launcher: `Image(app="Safari", mouse_callbacks={"Button1":
        lazy.spawn("open -a Safari")})`

    Args:
        filename: An image file: png, icns, pdf, svg, ... `~` is expanded; a
            relative path is from the config's folder.
        app: An app's own colour icon, by its name ("Safari"), bundle id
            ("com.apple.Safari") or path ("/Applications/Safari.app").
        symbol: An SF Symbol by name ("wifi"), in the widget's `foreground`.
        size: Points square. None: a bit taller than the widget's `fontsize`.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        filename: str | None = None,
        *,
        app: str | None = None,
        symbol: str | None = None,
        size: float | None = None,
        **kwargs: Any,
    ) -> None:
        given = [
            (kind, v)
            for kind, v in (
                ("file", filename),
                ("app", app),
                ("symbol", symbol),
            )
            if v is not None
        ]
        if len(given) != 1:
            raise ValueError("Image: give one of filename, app or symbol")
        kind, value = given[0]
        if not isinstance(value, str) or not value:
            raise ValueError(f"Image: {kind} must be a non-empty string")
        size = size_option("Image", "size", size)
        super().__init__(**kwargs)
        self.kind = kind
        self.value = paths.resolve(value) if kind == "file" else value
        self.size = size

    def icon(self) -> Icon:
        size = self.size if self.size is not None else default_size(self)
        color = self.foreground if self.kind == "symbol" else None
        return Icon(self.kind, self.value, float(size), color)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.value, image=self.icon())]
