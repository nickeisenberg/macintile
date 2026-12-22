"""Focus on an empty screen, as clicking its bare desktop does.

An empty group has no window to focus. Making macintile the front app
takes keystrokes away from the other screen, but macOS keeps the active
menu bar (and so its dimming, and where new windows open) on the old
display: only focusing a regular app's window there moves it. Clicking the
desktop does: Finder takes focus on that display. So macintile posts that
click, at the screen's centre, then puts the cursor back.

The click comes from a private event source at the session level, so it
does not count as the user's click (`input.user_switched_focus`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable

import Quartz

from macintile.geometry import Rect
from macintile.native import runloop, skylight

log = logging.getLogger(__name__)

# Windows at these layers under the point would take the click: normal
# windows (0) up to floating panels (3). The desktop's layer is negative.
_CLICKABLE_LAYERS = range(4)

# A window macintile just moved away (the group it hid) still shows where
# it was for a moment: look again this often, this many times.
RETRY = 0.05  # seconds
TRIES = 6

_source = None
_asked = 0  # bumped by each focus(): a newer one cancels older retries


def focus(frame: Rect, wanted: Callable[[], bool] | None = None) -> None:
    """Take focus onto a display.

    Args:
        frame: The display's full frame.
        wanted: Asked before each later look whether focus should still go
            there (the user may have moved it on meanwhile).
    """
    global _asked
    _asked += 1
    _try_focus(frame, _asked, TRIES, wanted)


def _try_focus(
    frame: Rect,
    asked: int,
    tries: int,
    wanted: Callable[[], bool] | None = None,
) -> None:
    if asked != _asked:
        log.debug("desktop focus: dropped (a newer one came)")
        return  # focus went somewhere else since
    if tries < TRIES and wanted is not None and not wanted():
        log.debug("desktop focus: dropped (focus moved on)")
        return
    x, y = frame.center
    covered = _covering(x, y)
    if not covered:
        log.debug("desktop focus: clicking the desktop at %.0f,%.0f", x, y)
        _click(x, y)
        return
    log.debug(
        "desktop focus: %.0f,%.0f covered by %s; %d tries left",
        x,
        y,
        covered,
        tries,
    )
    if tries == TRIES:
        skylight.focus_self()  # keystrokes go nowhere; menu bar stays
    if tries > 0:
        runloop.call_later(RETRY, _try_focus, frame, asked, tries - 1, wanted)


def window_at(x: float, y: float) -> bool:
    """Whether another app's (or our) window covers the point."""
    return bool(_covering(x, y))


def _covering(x: float, y: float) -> list[str]:
    """The owners of the windows `window_at` counts at the point."""
    found = []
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
            found.append(str(info.get("kCGWindowOwnerName")))
    return found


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
