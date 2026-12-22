"""Plain geometry helpers.

Coordinates are macOS Accessibility coordinates: origin at the top-left of the
primary display, y grows downwards.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

Margin = int | float | Sequence[int | float]


@dataclass(frozen=True)
class Rect:
    """A rectangle in Accessibility coordinates: points, y down."""

    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def center(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h / 2)

    def contains_point(self, px: float, py: float) -> bool:
        """Whether the point is inside (the right and bottom edges not)."""
        return self.x <= px < self.right and self.y <= py < self.bottom

    def intersection_area(self, other: Rect) -> float:
        """The area this rect shares with `other`; 0 if they don't meet."""
        dx = min(self.right, other.right) - max(self.x, other.x)
        dy = min(self.bottom, other.bottom) - max(self.y, other.y)
        return dx * dy if dx > 0 and dy > 0 else 0

    def shrink(self, margin: Margin) -> Rect:
        """Shrink by a margin.

        A number, or [top, right, bottom, left] like qtile.
        """
        if isinstance(margin, (int, float)):
            top = right = bottom = left = margin
        else:
            top, right, bottom, left = margin
        return Rect(
            self.x + left,
            self.y + top,
            max(1, self.w - left - right),
            max(1, self.h - top - bottom),
        )

    def rounded(self) -> Rect:
        """The rect with each value rounded to whole points."""
        return Rect(round(self.x), round(self.y), round(self.w), round(self.h))

    def close_to(self, other: Rect, tol: float = 1.0) -> bool:
        """Whether each value is within `tol` points of `other`'s."""
        return (
            abs(self.x - other.x) <= tol
            and abs(self.y - other.y) <= tol
            and abs(self.w - other.w) <= tol
            and abs(self.h - other.h) <= tol
        )

    def centered_size(self, w: float, h: float) -> Rect:
        """A `w` x `h` rect centred in this one."""
        return Rect(
            self.x + (self.w - w) / 2, self.y + (self.h - h) / 2, w, h
        ).rounded()

    def moved_between(self, src: Rect, dest: Rect) -> Rect:
        """This rect, inside `src`, taken to the same spot in `dest`.

        As far across the room it has to move in, its size kept (cut to fit
        `dest`), so a window in a corner stays in that corner.
        """
        w, h = min(self.w, dest.w), min(self.h, dest.h)

        def frac(pos: float, start: float, room: float) -> float:
            return min(1.0, max(0.0, (pos - start) / room)) if room > 0 else 0

        fx = frac(self.x, src.x, src.w - self.w)
        fy = frac(self.y, src.y, src.h - self.h)
        return Rect(
            dest.x + fx * (dest.w - w), dest.y + fy * (dest.h - h), w, h
        ).rounded()

    def centered(self, frac_w: float, frac_h: float) -> Rect:
        """A rect of the given fraction of this one's size, centred in it."""
        w, h = self.w * frac_w, self.h * frac_h
        return Rect(
            self.x + (self.w - w) / 2, self.y + (self.h - h) / 2, w, h
        ).rounded()


def hide_position(
    screen: Rect, size: tuple[float, float], others: Sequence[Rect]
) -> tuple[float, float]:
    """Where to park a window of `size` so it is (almost) off `screen`.

    macOS has no public API to hide one window of an app, so hidden windows are
    moved into a corner with a 1px sliver left on screen. The corner is
    chosen so the parked window does not land on a neighbouring display.
    """
    w, h = size
    candidates = [
        (screen.right - 1, screen.bottom - 1),  # bottom-right
        (screen.x - w + 1, screen.bottom - 1),  # bottom-left
        (screen.right - 1, screen.y - h + 1),  # top-right
        (screen.x - w + 1, screen.y - h + 1),  # top-left
    ]
    for x, y in candidates:
        r = Rect(x, y, w, h)
        if not any(r.intersection_area(o) > 0 for o in others):
            return (x, y)
    return candidates[0]


def stranded(frame: Rect, screens: Sequence[Rect]) -> bool:
    """Whether a window at `frame` is off every screen.

    Its centre is on none of them. Hidden (parked) windows are; so is one a
    crashed macintile left parked.
    """
    return not any(s.contains_point(*frame.center) for s in screens)
