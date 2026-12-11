"""Focus on an empty screen, as clicking its bare desktop does.

An empty group has no window to focus. Making macintile the front app
takes keystrokes away from the other screen, but macOS keeps the active
menu bar (and so its dimming, and where new windows open) on the old
display: only focusing a regular app's window there moves it. Clicking the
desktop does: Finder takes focus on that display. So macintile posts that
click, at the screen's centre, then puts the cursor back.

The click comes from a private event source at the session level, so it
does not count as the user's click (``input.user_switched_focus``).
"""

from __future__ import annotations

import Quartz

from macintile.geometry import Rect
from macintile.native import skylight

# Windows at these layers under the point would take the click: normal
# windows (0) up to floating panels (3). The desktop's layer is negative.
_CLICKABLE_LAYERS = range(4)

_source = None


def focus(frame: Rect) -> None:
    """Take focus onto the display whose full frame is ``frame``."""
    x, y = frame.center
    if _window_at(x, y):
        skylight.focus_self()  # keystrokes go nowhere; menu bar stays
        return
    _click(x, y)


def _window_at(x: float, y: float) -> bool:
    """Whether another app's (or our) window covers the point."""
    infos = Quartz.CGWindowListCopyWindowInfo(
        Quartz.kCGWindowListOptionOnScreenOnly
        | Quartz.kCGWindowListExcludeDesktopElements,
        Quartz.kCGNullWindowID,
    )
    for info in infos or ():
        if info.get("kCGWindowLayer") not in _CLICKABLE_LAYERS:
            continue
        if info.get("kCGWindowAlpha", 1) == 0:
            continue
        b = info.get("kCGWindowBounds") or {}
        r = Rect(
            b.get("X", 0), b.get("Y", 0), b.get("Width", 0), b.get("Height", 0)
        )
        # parked windows leave a 1px sliver; ignore anything that thin
        if r.w > 1 and r.h > 1 and r.contains_point(x, y):
            return True
    return False


def _click(x: float, y: float) -> None:
    global _source
    if _source is None:
        _source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStatePrivate)
    home = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    point = Quartz.CGPoint(x, y)
    for kind in (Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp):
        event = Quartz.CGEventCreateMouseEvent(
            _source, kind, point, Quartz.kCGMouseButtonLeft
        )
        Quartz.CGEventPost(Quartz.kCGSessionEventTap, event)
    Quartz.CGWarpMouseCursorPosition(home)
    Quartz.CGAssociateMouseAndMouseCursorPosition(True)
