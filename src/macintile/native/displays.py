"""The displays, in Accessibility coordinates (origin at the top-left of the
primary display, y down); AppKit's are bottom-left, y up."""

from __future__ import annotations

from typing import Any

from AppKit import NSScreen

from macintile.geometry import Rect


def screen_rects() -> list[tuple[Rect, Rect]]:
    """(usable rect, full frame) per display. The primary display (with the
    menu bar) comes first, then the others left to right."""
    screens = list(NSScreen.screens())
    if not screens:
        return []
    primary_h = screens[0].frame().size.height

    def flip(r: Any) -> Rect:
        return Rect(
            r.origin.x,
            primary_h - (r.origin.y + r.size.height),
            r.size.width,
            r.size.height,
        )

    out = [(flip(s.visibleFrame()), flip(s.frame())) for s in screens]
    return out[:1] + sorted(out[1:], key=lambda r: (r[1].x, r[1].y))
