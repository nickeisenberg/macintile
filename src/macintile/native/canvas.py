"""`macintile.canvas.Canvas` drawn with AppKit, for popups and decorations.

On the view being drawn, a flipped one: y down.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from AppKit import (
    NSBezierPath,
    NSBoldFontMask,
    NSColor,
    NSFont,
    NSFontAttributeName,
    NSFontManager,
    NSForegroundColorAttributeName,
    NSMakeRect,
    NSMutableAttributedString,
)

from macintile.color import RGBA
from macintile.widget.base import Icon

log = logging.getLogger(__name__)

_fonts: dict[tuple[str | None, float, bool], Any] = {}


def font(name: str | None, size: float, bold: bool = False) -> Any:
    """A font at a size.

    Args:
        name: Its name. None: the system's.
        size: Points.
        bold: Its bold version (the font itself if it has none).
    """
    key = (name, size, bold)
    found = _fonts.get(key)
    if found is None:
        if bold:
            found = NSFontManager.sharedFontManager().convertFont_toHaveTrait_(
                font(name, size), NSBoldFontMask
            )
        else:
            if name is not None:
                found = NSFont.fontWithName_size_(name, size)
                if found is None:
                    log.warning("no font named %r; using the system's", name)
            if found is None:
                found = NSFont.systemFontOfSize_(size)
        _fonts[key] = found
    return found


def colour(rgba: RGBA) -> Any:
    return NSColor.colorWithSRGBRed_green_blue_alpha_(*rgba)


def string(
    text: str, rgba: RGBA, name: str | None, size: float, bold: bool = False
) -> Any:
    """`text` in a font and colour, ready to draw or measure."""
    return NSMutableAttributedString.alloc().initWithString_attributes_(
        text,
        {
            NSFontAttributeName: font(name, size, bold),
            NSForegroundColorAttributeName: colour(rgba),
        },
    )


def measure(text: str, name: str | None, size: float) -> tuple[float, float]:
    """The width and line height of `text`."""
    s = string(text or " ", (0, 0, 0, 1), name, size).size()
    return (s.width if text else 0.0), s.height


class NativeCanvas:
    """A `Canvas` on the view being drawn.

    Args:
        scroll: Points to shift the drawing up by, for a popup taller than its
            display.
    """

    def __init__(self, scroll: float = 0.0) -> None:
        self.dy = -scroll

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: RGBA,
        font: str | None,
        size: float,
    ) -> None:
        string(s, color, font, size).drawAtPoint_((x, y + self.dy))

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        radius: float = 0,
    ) -> None:
        colour(color).set()
        r = NSMakeRect(x, y + self.dy, w, h)
        if radius > 0:
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                r, radius, radius
            ).fill()
        else:
            NSBezierPath.fillRect_(r)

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
        colour(color).set()
        half = width / 2
        r = NSMakeRect(x + half, y + self.dy + half, w - width, h - width)
        if radius > 0:
            path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                r, radius, radius
            )
        else:
            path = NSBezierPath.bezierPathWithRect_(r)
        path.setLineWidth_(width)
        path.stroke()

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: RGBA,
        width: float = 1,
    ) -> None:
        colour(color).set()
        path = NSBezierPath.bezierPath()
        path.moveToPoint_((x1, y1 + self.dy))
        path.lineToPoint_((x2, y2 + self.dy))
        path.setLineWidth_(width)
        path.stroke()

    def polygon(
        self, points: Sequence[tuple[float, float]], color: RGBA
    ) -> None:
        if len(points) < 3:
            return
        colour(color).set()
        path = NSBezierPath.bezierPath()
        (x0, y0), *rest = points
        path.moveToPoint_((x0, y0 + self.dy))
        for x, y in rest:
            path.lineToPoint_((x, y + self.dy))
        path.closePath()
        path.fill()

    def image(self, icon: Icon, x: float, y: float) -> None:
        from macintile.native import image  # it draws with this module

        image.draw(icon, x, y + self.dy)

    def measure(
        self, s: str, font: str | None, size: float
    ) -> tuple[float, float]:
        return measure(s, font, size)
