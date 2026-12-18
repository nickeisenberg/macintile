"""A picture: an image file, an app's own icon or an SF Symbol."""

from __future__ import annotations

import math
import os
from collections.abc import Sequence
from string import Formatter
from typing import Any, cast

from macintile.color import RGBA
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


def pictures_option(
    widget: str, option: str, value: object
) -> tuple[str, ...]:
    """A list of image files, lowest level first (one file: always it),
    checked as the config loads; ``~`` expanded."""
    if value is None:
        return ()
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, Sequence):
        raise ValueError(
            f"{widget}: {option} must be a list of image files, "
            f"lowest level first: {value!r}"
        )
    return tuple(cast(str, picture_option(widget, option, v)) for v in value)


# -- {image}: where in a widget's text its picture goes -----------------------

IMAGE = "{image}"
_MARK = "\0"  # what {image} formats to, to split at: never in real text


def has_image(text: str, formatted: bool = True) -> bool:
    """Whether ``text`` has an ``{image}`` field: a format string's
    field (``formatted``), or else the literal ``{image}``."""
    if not formatted:
        return IMAGE in text
    try:
        return any(
            name == "image" for _, name, _, _ in Formatter().parse(text)
        )
    except ValueError:
        return False  # a bad format: check_format says so


def text_option(
    widget: str,
    option: str,
    text: object,
    image_option: str,
    image: object,
    formatted: bool = True,
) -> str:
    """A widget's text option, checked against its picture option as the
    config loads: the picture goes where ``{image}`` is in the text, so
    each needs the other; given only one, the config fails rather than
    the bar silently leaving it out. An empty text is the exception: it
    shows nothing in that state, picture or not (a VPN's icon only
    while connected)."""
    if not isinstance(text, str):
        raise ValueError(f"{widget}: {option} must be a string: {text!r}")
    has = has_image(text, formatted)
    if has and not image:
        raise ValueError(
            f"{widget}: {option} {text!r} has {{image}}, but {image_option} "
            "is not set"
        )
    if image and not has and text:
        raise ValueError(
            f"{widget}: {image_option} is set, but {option} {text!r} has no "
            "{image} to put it in"
        )
    return text


def icon(
    w: Widget, path: str | None, size: float | None, alpha: float = 1.0
) -> Icon | None:
    """The picture ``path`` as ``w`` draws it: ``size`` points square
    (None: a bit taller than its text)."""
    if path is None:
        return None
    side = size if size is not None else default_size(w)
    return Icon("file", path, float(side), None, alpha)


def render(
    text: str,
    image: Icon | None = None,
    color: RGBA | None = None,
    fields: dict[str, Any] | None = None,
) -> list[Piece]:
    """``text`` as pieces, the picture ``image`` where ``{image}`` is:
    text, picture, text. ``fields``: ``text`` is a format string, filled
    in with them; None: plain text, only ``{image}`` in it means
    anything. ``color``: the text's (None: the widget's foreground)."""
    if fields is not None:
        parts = text.format(image=_MARK, **fields).split(_MARK)
    else:
        parts = text.split(IMAGE)
    out: list[Piece] = []
    for i, part in enumerate(parts):
        if i > 0 and image is not None:
            out.append(Piece(image.value, image=image))
        if part:
            out.append(Piece(part, color))
    return out
