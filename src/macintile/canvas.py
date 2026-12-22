"""What popup styles and bar decorations draw on, free of AppKit.

`Canvas` is the drawing API (`macintile.native.canvas` draws it with
AppKit). `Recording` is a canvas that keeps what is drawn on it as plain
data (`Op` s), so drawing can happen in pure code and be compared,
cached and replayed later on a real canvas (`replay`): the bar draws
its decorations that way.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol

from macintile.color import RGBA

if TYPE_CHECKING:
    from macintile.widget.base import Icon


class Canvas(Protocol):
    """What a popup style or a bar decoration draws on.

    Points, y down, the origin at the popup's or the bar's top-left.
    """

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: RGBA,
        font: str | None,
        size: float,
    ) -> None:
        """`s` with its line's top-left at (x, y)."""
        ...

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        radius: float = 0,
    ) -> None:
        """A filled rectangle, its corners rounded by `radius`."""
        ...

    def frame(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        width: float = 1,
        radius: float = 0,
    ) -> None:
        """A rectangle's outline, `width` thick, inside the rectangle."""
        ...

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: RGBA,
        width: float = 1,
    ) -> None:
        """A straight line."""
        ...

    def polygon(
        self, points: Sequence[tuple[float, float]], color: RGBA
    ) -> None:
        """A filled polygon through `points`."""
        ...

    def image(self, icon: Icon, x: float, y: float) -> None:
        """Draw a picture in the `icon.size` square at (x, y).

        An app's icon, an image file, ...; (x, y) is its top-left.
        """
        ...

    def measure(
        self, s: str, font: str | None, size: float
    ) -> tuple[float, float]:
        """The size (width, line height) of `s` in a font and size.

        A font of None is the system's.
        """
        ...


Op = tuple[Any, ...]
"""One drawing call, as data: the method's name, then its arguments."""


class Recording:
    """A `Canvas` that keeps its drawing as `ops`.

    Measuring is passed to `measure`.
    """

    def __init__(self, measure: Any = None) -> None:
        self.ops: list[Op] = []
        self._measure = measure

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: RGBA,
        font: str | None,
        size: float,
    ) -> None:
        self.ops.append(("text", x, y, s, color, font, size))

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        radius: float = 0,
    ) -> None:
        self.ops.append(("rect", x, y, w, h, color, radius))

    def frame(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        width: float = 1,
        radius: float = 0,
    ) -> None:
        self.ops.append(("frame", x, y, w, h, color, width, radius))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: RGBA,
        width: float = 1,
    ) -> None:
        self.ops.append(("line", x1, y1, x2, y2, color, width))

    def polygon(
        self, points: Sequence[tuple[float, float]], color: RGBA
    ) -> None:
        self.ops.append(("polygon", tuple(points), color))

    def image(self, icon: Icon, x: float, y: float) -> None:
        self.ops.append(("image", icon, x, y))

    def measure(
        self, s: str, font: str | None, size: float
    ) -> tuple[float, float]:
        if self._measure is None:
            raise RuntimeError("this Recording can't measure text")
        return self._measure(s, font, size)


def replay(ops: Sequence[Op], canvas: Canvas) -> None:
    """Draw recorded `ops` on `canvas`."""
    for op in ops:
        getattr(canvas, op[0])(*op[1:])
