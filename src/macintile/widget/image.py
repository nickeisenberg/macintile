"""A picture: an image file, an app's own icon or an SF Symbol."""

from __future__ import annotations

import math
import os
from typing import Any

from macintile.widget.base import Context, Icon, Piece, Widget


def size_option(widget: str, option: str, value: object) -> float | None:
    """A picture's size option (None: not set), checked as the config
    loads."""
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


def default_size(w: Widget) -> float:
    """A picture's size when none is given: a bit taller than the
    widget's text."""
    return round(w.fontsize * 1.25)


class Image(Widget):
    """A picture, ``size`` points square (None: a bit taller than the
    widget's ``fontsize``), from one of:

    - ``filename``: an image file (png, icns, pdf, svg, ...), as qtile's
      ``Image``; ``~`` is expanded
    - ``app``: an app's own colour icon, by its name ("Safari"), bundle
      id ("com.apple.Safari") or path ("/Applications/Safari.app")
    - ``symbol``: an SF Symbol by name ("wifi"), in the widget's
      ``foreground``

    Give it ``mouse_callbacks`` to make it a button, e.g. a launcher:
    ``Image(app="Safari", mouse_callbacks={"Button1":
    lazy.spawn("open -a Safari")})``."""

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
        self.value = os.path.expanduser(value) if kind == "file" else value
        self.size = size

    def icon(self) -> Icon:
        size = self.size if self.size is not None else default_size(self)
        color = self.foreground if self.kind == "symbol" else None
        return Icon(self.kind, self.value, float(size), color)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.value, image=self.icon())]


def picture_option(widget: str, option: str, value: object) -> str | None:
    """An image file option (None: not set), checked as the config
    loads; ``~`` expanded."""
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValueError(f"{widget}: {option} must be an image file's path")
    return os.path.expanduser(value)


def picture(w: Widget, path: str, size: float | None) -> Piece:
    """A piece showing the image file ``path``, ``size`` points square
    (None: as ``Image``'s default, from ``w``'s fontsize)."""
    side = size if size is not None else default_size(w)
    return Piece(path, image=Icon("file", path, float(side)))
