"""The displays, in Accessibility coordinates.

The origin is at the top-left of the primary display, y down; AppKit's are
bottom-left, y up.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from AppKit import NSApplication, NSMenu, NSScreen
from CoreFoundation import (
    CFPreferencesAppSynchronize,
    CFPreferencesCopyAppValue,
    kCFPreferencesAnyApplication,
)

from macintile.bar.layout import Notch
from macintile.geometry import Rect


class Display(NamedTuple):
    rect: Rect  # usable: no menu bar, no Dock
    frame: Rect  # the whole display
    notch: Notch | None  # its camera notch, if it has one


def _notch(screen: Any) -> Notch | None:
    """The camera notch of a MacBook's display (macOS 12 and later)."""
    if not hasattr(screen, "safeAreaInsets"):
        return None
    height = screen.safeAreaInsets().top
    if height <= 0:
        return None
    left = screen.auxiliaryTopLeftArea()
    right = screen.auxiliaryTopRightArea()
    x0 = screen.frame().origin.x
    if left.size.width <= 0 or right.size.width <= 0:
        return None
    return Notch(left.size.width, right.origin.x - x0, height)


def ordered_screens() -> list[NSScreen]:
    """The NSScreens in macintile's order.

    The primary display (with the menu bar) first, then the others left to
    right.
    """
    screens = list(NSScreen.screens())
    if not screens:
        return []

    def key(s: NSScreen) -> tuple[float, float]:
        f = s.frame()  # y up: higher first, as y down sorts it
        return (f.origin.x, -(f.origin.y + f.size.height))

    return screens[:1] + sorted(screens[1:], key=key)


def screen_rects() -> list[Display]:
    """Each display, in `ordered_screens`' order."""
    screens = ordered_screens()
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

    return [
        Display(flip(s.visibleFrame()), flip(s.frame()), _notch(s))
        for s in screens
    ]


def menu_bar_height() -> float:
    """The system menu bar's height (it is the same on every display)."""
    app = NSApplication.sharedApplication()
    if app.mainMenu() is None:  # macintile shows none: it only asks
        app.setMainMenu_(NSMenu.alloc().init())
    menu = app.mainMenu()
    return float(menu.menuBarHeight()) if menu is not None else 0.0


def menu_bar_hidden() -> bool:
    """Whether the menu bar is set to hide.

    "Automatically hide and show the menu bar": Always.
    """
    CFPreferencesAppSynchronize(kCFPreferencesAnyApplication)
    value = CFPreferencesCopyAppValue(
        "_HIHideMenuBar", kCFPreferencesAnyApplication
    )
    return bool(value)
