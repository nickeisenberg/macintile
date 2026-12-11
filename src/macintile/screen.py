"""Runtime screens (monitors)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .geometry import Rect

if TYPE_CHECKING:
    from .group import Group


class Screen:
    def __init__(self, wm: Any, index: int, rect: Rect, frame: Rect) -> None:
        self.wm = wm
        self.index = index
        self.rect = rect  # usable area (no menu bar / Dock)
        self.frame = frame  # whole display
        self.group: Group | None = None

    # -- commands (lazy.screen...) ------------------------------------------

    def select(self, sel: str, key: Any) -> Any:
        if sel == "group":
            return self.group
        if sel == "layout":
            return self.group.layout if self.group else None
        if sel == "window":
            return self.group.current_window if self.group else None
        return None

    def next_group(self) -> None:
        self.wm.cycle_group(self, 1)

    def prev_group(self) -> None:
        self.wm.cycle_group(self, -1)

    def __repr__(self) -> str:
        return f"<Screen {self.index} {self.rect}>"
