"""Managed windows: an AX window plus macintile's state for it, and the
qtile-style commands ``lazy.window`` runs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from macintile.geometry import Rect

if TYPE_CHECKING:
    from macintile.group import Group
    from macintile.native.ax import AXWindow


class Window:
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

    @property
    def name(self) -> str:
        return self.ax.title or ""

    @property
    def app(self) -> str:
        return self.ax.app.name or ""

    @property
    def floating(self) -> bool:
        return self.group is not None and self in self.group.floating

    # -- commands (lazy.window...) ------------------------------------------

    def kill(self) -> None:
        self.ax.close()

    def focus(self) -> None:
        self.wm.focus_window(self)

    def toggle_floating(self) -> None:
        self.wm.toggle_floating(self)

    def toggle_fullscreen(self) -> None:
        self.wm.toggle_fullscreen(self)

    def togroup(self, group_name: str, switch_group: bool = False) -> None:
        self.wm.move_window_to_group(self, str(group_name), switch_group)

    def bring_to_front(self) -> None:
        self.ax.raise_()

    def info(self) -> dict[str, Any]:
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
