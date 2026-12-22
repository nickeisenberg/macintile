"""Layout base class.

Layouts are pure: they keep an ordered model of their windows and turn it into
rectangles. They never touch the OS. Commands (`left`, `shuffle_up`, ...)
only mutate that model; the window manager re-applies geometry and moves focus
to `current_window` afterwards.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Hashable, Sequence
from typing import TYPE_CHECKING, Any, TypeVar

from macintile import color
from macintile.geometry import Margin, Rect

if TYPE_CHECKING:
    from typing_extensions import Self

Win = Hashable
# (window, rect) to show the window there, or (window, None) to hide it.
Placement = tuple[Win, Rect | None]
_L = TypeVar("_L", bound="Layout")


def min_size(win: Win) -> tuple[float, float]:
    """The smallest (width, height) `win` takes, as learned from the app.

    A window may refuse to get smaller: Chrome stops at 500x375. (0, 0) when
    unknown.
    """
    return getattr(win, "min_size", (0.0, 0.0))


def margin_sum(margin: Margin) -> tuple[float, float]:
    """A margin's total (horizontal, vertical) size."""
    if isinstance(margin, (int, float)):
        return 2 * margin, 2 * margin
    top, right, bottom, left = margin
    return left + right, top + bottom


def split(
    start: float,
    total: float,
    weights: Sequence[float],
    mins: Sequence[float],
) -> list[tuple[int, int]]:
    """Split `total` points from `start` into (offset, length) spans.

    In proportion to `weights`, but none under its `mins`: a span that would be
    too small gets its minimum, and the others share the rest. When the
    minimums do not fit, every span gets its minimum and they overlap evenly,
    so all stay within `total`.

    Args:
        start: Where the first span starts.
        total: The points to share.
        weights: Each span's share.
        mins: Each span's smallest length.
    """
    n = len(weights)
    over = sum(mins) - total
    if over > 0:
        step = over / (n - 1) if n > 1 else 0
        out = []
        edge = start
        for m in mins:
            a = math.floor(edge + 0.5)
            out.append((a, min(math.floor(m + 0.5), int(total))))
            edge += m - step
        return out
    fixed: set[int] = set()
    while True:
        free = [i for i in range(n) if i not in fixed]
        rest = total - sum(mins[i] for i in fixed)
        wsum = sum(weights[i] for i in free) or 1
        lengths = [
            float(mins[i]) if i in fixed else weights[i] * rest / wsum
            for i in range(n)
        ]
        short = {i for i in free if lengths[i] < mins[i]}
        if not short:
            break
        fixed |= short
    out = []
    edge = start
    for length in lengths:
        a = math.floor(edge + 0.5)
        edge += length
        out.append((a, math.floor(edge + 0.5) - a))
    return out


class Layout(ABC):
    """The base of every layout: the focused window's border.

    Every layout takes these options. It also takes qtile's other border
    options (`border_normal`, ...), so a qtile config loads, but does not
    draw them.

    Args:
        border_width: The focused window's border width in points. 0: none.
        border_focus: The focused window's border colour, `"#rrggbb"`; a list
            gives its first colour.
        border_radius: How round the border's corners are. None: each
            window's own, as macOS rounds it.
    """

    _options: dict[str, Any]  # as given, for clone()

    def __new__(cls, *args: Any, **options: Any) -> Self:
        self = super().__new__(cls)
        self._options = options
        return self

    def __init__(
        self,
        *,
        border_width: float,
        border_focus: str | list[str],
        border_radius: float | None,
    ) -> None:
        color.parse(border_focus)  # a bad colour fails the config
        self.border_width = border_width
        self.border_focus = border_focus
        self.border_radius = border_radius

    @property
    def name(self) -> str:
        return type(self).__name__.lower()

    def clone(self: _L) -> _L:
        """A fresh, empty layout with the same options (one per group)."""
        return type(self)(**self._options)

    @abstractmethod
    def add_client(self, client: Win) -> None: ...

    @abstractmethod
    def remove(self, client: Win) -> Win | None:
        """Remove a window; return the window that should get focus next."""

    @abstractmethod
    def focus(self, client: Win) -> None:
        """The OS focused `client`; make it the layout's current window."""

    @abstractmethod
    def get_windows(self) -> list[Win]: ...

    @property
    @abstractmethod
    def current_window(self) -> Win | None: ...

    @abstractmethod
    def arrange(self, rect: Rect) -> list[Placement]: ...

    def __contains__(self, client: Win) -> bool:
        return client in self.get_windows()

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {len(self.get_windows())} windows>"
