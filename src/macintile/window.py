"""Managed windows.

An AX window plus macintile's state for it, and the qtile-style commands
`lazy.window` runs.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from macintile.geometry import Rect

if TYPE_CHECKING:
    from macintile.group import Group
    from macintile.native.ax import AXWindow

# The title is read on macintile's main thread, on every bar redraw. A
# window whose app answers slowly (hung: each read waits out
# Accessibility's timeout) keeps its last title, not asked again for a
# while, so it can't stall macintile again and again.
SLOW_TITLE = 0.1  # seconds: a read this long counts as slow
TITLE_BACKOFF = 5.0  # seconds

_clock = time.monotonic  # tests replace it


class Window:
    """A managed window: its Accessibility element, its group, its commands."""

    def __init__(self, ax: AXWindow, wm: Any) -> None:
        self.ax = ax
        self.wm = wm
        self.group: Group | None = None
        self.hidden = False  # parked off-screen by us
        self.saved_rect: Rect | None = None  # where it was before we hid it
        self.pre_fullscreen_rect: Rect | None = None
        self.placed: Rect | None = None  # where macintile last put it
        # the smallest size the app lets it take, learned when it refused
        # to go smaller (layouts read it to share space around it)
        self.min_size: tuple[float, float] = (0.0, 0.0)
        self._title = ""  # the last title read
        self._title_retry = 0.0  # a slow app: when to read it again

    @property
    def name(self) -> str:
        start = _clock()
        if start < self._title_retry:
            return self._title
        title = self.ax.title
        took = _clock() - start
        if took >= SLOW_TITLE:
            self._title_retry = start + took + TITLE_BACKOFF
            if title is None:  # timed out: keep the last one shown
                return self._title
        self._title = title or ""
        return self._title

    @property
    def app(self) -> str:
        return self.ax.app.name or ""

    @property
    def floating(self) -> bool:
        return self.group is not None and self in self.group.floating

    # -- commands (lazy.window...) ------------------------------------------

    def kill(self) -> None:
        """Close the window, as its close button does: `lazy.window.kill()`."""
        self.ax.close()

    def focus(self) -> None:
        self.wm.focus_window(self)

    def toggle_floating(self) -> None:
        """Float the window, or tile it again.

        `lazy.window.toggle_floating()`.
        """
        self.wm.toggle_floating(self)

    def toggle_fullscreen(self) -> None:
        """Make the window fill its screen, or put it back.

        `lazy.window.toggle_fullscreen()`.
        """
        self.wm.toggle_fullscreen(self)

    def togroup(self, group_name: str, switch_group: bool = False) -> None:
        """Move the window to another group: `lazy.window.togroup("3")`.

        Args:
            group_name: The group's name.
            switch_group: Show that group too, and keep the window focused.
        """
        self.wm.move_window_to_group(self, str(group_name), switch_group)

    def bring_to_front(self) -> None:
        """Raise the window above the others."""
        self.ax.raise_()

    def info(self) -> dict[str, Any]:
        """What macintile knows of the window, for scripts and logs.

        Returns:
            The app's name and bundle id, the window's title, its group,
            whether it floats, and its frame.
        """
        return {
            "app": self.app,
            "bundle_id": self.ax.app.bundle_id,
            "name": self.name,
            "group": self.group.name if self.group else None,
            "floating": self.floating,
            "frame": self.ax.frame(),
        }

    def __repr__(self) -> str:
        return f"<Window {self.app}: {self.name!r}>"
