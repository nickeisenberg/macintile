"""Runtime screens (monitors)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from macintile.geometry import Rect

if TYPE_CHECKING:
    from macintile.bar.layout import BarGeometry
    from macintile.group import Group


class Screen:
    """A running screen: one display, the group it shows, its bars' room.

    Args:
        wm: The window manager.
        index: Its index: 0 is the main display.
        rect: Where windows go (less the bars and the menu bar).
        frame: The whole display.
        bars: Its bars' geometry, by position.
    """

    def __init__(
        self,
        wm: Any,
        index: int,
        rect: Rect,
        frame: Rect,
        bars: dict[str, BarGeometry] | None = None,
    ) -> None:
        self.wm = wm
        self.index = index
        self.rect = rect  # usable area (no menu bar / Dock / bar)
        self.frame = frame  # whole display
        # where its bars are, by position ("top", "bottom")
        self.bars: dict[str, BarGeometry] = bars or {}
        self.group: Group | None = None

    # -- commands (lazy.screen...) ------------------------------------------

    def select(self, sel: str, key: Any) -> Any:
        """Resolve `lazy.screen.group`, `.layout` or `.window`."""
        if sel == "group":
            return self.group
        if sel == "layout":
            return self.group.layout if self.group else None
        if sel == "window":
            return self.group.current_window if self.group else None
        return None

    def next_group(self) -> None:
        """Show the next group that belongs on this screen, wrapping."""
        self.wm.cycle_group(self, 1)

    def prev_group(self) -> None:
        """Show the previous group that belongs on this screen, wrapping."""
        self.wm.cycle_group(self, -1)

    def __repr__(self) -> str:
        return f"<Screen {self.index} {self.rect}>"


def affine_screen(group: Group, screens: Sequence[Screen]) -> Screen | None:
    """The screen a group is pinned to, if that display exists."""
    aff = group.screen_affinity
    return (
        screens[aff] if aff is not None and 0 <= aff < len(screens) else None
    )


def assign_groups(
    screens: Sequence[Screen],
    groups: Sequence[Group],
    previous: Sequence[Group | None],
) -> None:
    """Give every screen a group.

    The one it showed before, else the first free group pinned to it, else any
    free group.

    Args:
        screens: The screens.
        groups: The groups.
        previous: The group each screen showed before, by index.
    """
    shown: set[Group] = set()

    def first_free(screen: Screen) -> Group | None:
        free = [g for g in groups if g not in shown]
        pinned = [g for g in free if affine_screen(g, screens) is screen]
        return (pinned or free or [None])[0]

    for s in screens:
        g = previous[s.index] if s.index < len(previous) else None
        if g is None or g in shown:
            g = first_free(s)
        s.group = g
        if g is not None:
            shown.add(g)
    for g in groups:
        g.screen = None
    for s in screens:
        if s.group is not None:
            s.group.screen = s
