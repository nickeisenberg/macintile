"""The focused window's border.

macOS lets no app draw on another's window, so the border is a window of
our own: transparent, click-through, the size of the focused window and
laid over it, drawing only a rounded outline along its edge. It is ordered
just above that window, so windows in front of the focused one still cover
it, as they would its own border.
"""

from __future__ import annotations

import Quartz
from AppKit import (
    NSBackingStoreBuffered,
    NSColor,
    NSMakeRect,
    NSPanel,
    NSScreen,
    NSWindowAbove,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorMoveToActiveSpace,
    NSWindowCollectionBehaviorTransient,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)

from macintile.color import RGBA
from macintile.geometry import Rect


def _level(wid: int) -> int:
    """The window level (CG layer) of window `wid`; 0 if unknown."""
    infos = Quartz.CGWindowListCopyWindowInfo(
        Quartz.kCGWindowListOptionIncludingWindow, wid
    )
    for info in infos or ():
        return int(info.get("kCGWindowLayer", 0))
    return 0


class Border:
    """The focused window's border: an outline window laid over it."""

    def __init__(self) -> None:
        panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 10, 10),
            NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered,
            False,
        )
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(False)
        panel.setIgnoresMouseEvents_(True)
        panel.setReleasedWhenClosed_(False)
        panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorMoveToActiveSpace
            | NSWindowCollectionBehaviorTransient
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        view = panel.contentView()
        view.setWantsLayer_(True)
        layer = view.layer()
        layer.setCornerCurve_(Quartz.kCACornerCurveContinuous)
        self.panel = panel
        self.layer = layer
        self._look: tuple[float, RGBA, float] | None = None

    def show(
        self, frame: Rect, wid: int, width: float, rgba: RGBA, radius: float
    ) -> None:
        """Outline a window, just above it.

        Args:
            frame: The window's frame, in Accessibility coordinates.
            wid: The window's number.
            width: The border's width.
            rgba: Its colour.
            radius: How round its corners are.
        """
        look = (width, rgba, radius)
        if look != self._look:
            self._look = look
            self.layer.setBorderWidth_(width)
            self.layer.setBorderColor_(
                NSColor.colorWithSRGBRed_green_blue_alpha_(*rgba).CGColor()
            )
            self.layer.setCornerRadius_(radius)
        screens = NSScreen.screens()
        if not screens:  # all displays asleep, say
            self.hide()
            return
        primary_h = screens[0].frame().size.height
        self.panel.setFrame_display_(
            NSMakeRect(
                frame.x, primary_h - (frame.y + frame.h), frame.w, frame.h
            ),
            True,
        )
        self.panel.setLevel_(_level(wid))
        self.panel.orderWindow_relativeTo_(NSWindowAbove, wid)

    def hide(self) -> None:
        """Take the border off screen."""
        self.panel.orderOut_(None)
