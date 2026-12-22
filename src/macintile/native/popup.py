"""A widget's popup menu (`macintile.popup`), drawn as a standard menu.

Under the widget; over it, on a bottom bar.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import cache
from typing import Any

import objc
from AppKit import (
    NSControlStateValueOff,
    NSControlStateValueOn,
    NSEvent,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSObject,
    NSScreen,
    NSSlider,
    NSView,
)

from macintile.geometry import Rect
from macintile.popup import (
    EMPTY,
    Entries,
    Entry,
    Item,
    Separator,
    Slider,
    Submenu,
    contents,
)
from macintile.popupstyle.base import Spot, opens_up

log = logging.getLogger(__name__)

SLIDER_SIZE = (240, 30)  # points, the slider's line of the menu
SLIDER_INSET = 18  # points left and right of it
ICON_SIZE = 16.0  # points square of a line's icon, as macOS menus have


def _set_icon(mi: Any, entry: Item | Submenu) -> None:
    """Show the line's icon, if it has one, before its title."""
    if entry.icon is None:
        return
    from macintile.native import image  # loads (and keeps) pictures

    found = image.image(entry.icon.icon(ICON_SIZE))
    if found is None:
        return
    found = found.copy()  # a sized copy: the kept one stays as it is
    found.setSize_((ICON_SIZE, ICON_SIZE))
    mi.setImage_(found)


# a shortcut's signs (`macintile.keys.shortcut`) as NSMenuItem takes them
MODIFIER_FLAGS = {
    "\u21e7": 1 << 17,
    "\u2303": 1 << 18,
    "\u2325": 1 << 19,
    "\u2318": 1 << 20,
}
KEY_CHARACTERS = {
    "\u21a9": "\r",
    "\u21e5": "\t",
    "Space": " ",
    "\u232b": "\b",
    "\u238b": "\x1b",
    "\u2191": "\uf700",
    "\u2193": "\uf701",
    "\u2190": "\uf702",
    "\u2192": "\uf703",
}


class _Target(NSObject):
    """Runs the Python callables behind the menu's items and slider."""

    def initWithActions_(self, actions: list[Callable[..., Any]]) -> Any:
        self = objc.super(_Target, self).init()
        if self is None:
            return None
        self.actions = actions
        return self

    def pick_(self, sender: Any) -> None:
        self._run(sender.tag())

    def slide_(self, sender: Any) -> None:
        self._run(sender.tag(), float(sender.doubleValue()))

    @objc.python_method
    def _run(self, index: int, *args: Any) -> None:
        try:
            self.actions[index](*args)
        except Exception:
            log.exception("a popup menu's action failed")


class _Filler(NSObject):
    """A submenu's delegate.

    Fills it with its lines each time it is about to open, so a function's
    lines are made then, not when the menu is.
    """

    def initWithEntries_target_actions_(
        self,
        entries: Entries,
        target: Any,
        actions: list[Callable[..., Any]],
    ) -> Any:
        self = objc.super(_Filler, self).init()
        if self is None:
            return None
        self.entries = entries
        self.target = target
        self.actions = actions
        return self

    def menuNeedsUpdate_(self, menu: Any) -> None:
        menu.removeAllItems()
        for entry in contents(self.entries):
            menu.addItem_(_item(entry, self.target, self.actions))


# the menu that is open, and what opened it. `show` runs until its menu
# closes, but a key pressed meanwhile runs `show` again, inside it
_open: tuple[Any, object] | None = None
# what to show once the open menu has closed
_next: tuple[list[Entry], Rect | None, Spot | None, object] | None = None


def show(
    entries: list[Entry],
    anchor: Rect | None,
    spot: Spot | None = None,
    owner: object = None,
) -> None:
    """Show the menu with its top-left at the widget's bottom-left.

    At the pointer without one; over the widget if it doesn't fit under it.
    With a `spot`, there. Returns once it closes.

    While a menu is open, that one closes, and this one is shown after it; or
    not at all if both have the same `owner` (its key pressed again).
    """
    global _open, _next
    if _open is not None:
        same = owner is not None and _open[1] == owner
        _next = None if same else (entries, anchor, spot, owner)
        close()
        return
    _next = (entries, anchor, spot, owner)
    while _next is not None:
        entries, anchor, spot, owner = _next
        _next = None
        actions: list[Callable[..., Any]] = []
        target = _Target.alloc().initWithActions_(actions)
        target.fillers = []  # a menu's delegate is weak: they live as long
        menu = _menu(entries, target, actions)
        if spot is not None:
            point = spot_point(menu, spot)
        elif anchor is not None:
            point = menu_point(menu, anchor)
        else:
            point = pointer_point(menu)
        _open = (menu, owner)
        try:
            menu.popUpMenuPositioningItem_atLocation_inView_(None, point, None)
        finally:
            _open = None


def close() -> None:
    """Close the standard menu that is open, if one is."""
    if _open is not None:
        _open[0].cancelTracking()


@cache
def menu_padding() -> float:
    """The points a standard menu has over its first line, and under its last.

    macOS puts the first line at the point a menu is shown at, and this much of
    the menu above it. It differs by macOS version, and nothing gives it: a
    menu's height less its lines', half of it at each end.
    """

    def height(lines: int) -> float:
        menu = NSMenu.alloc().init()
        for _ in range(lines):
            menu.addItem_(NSMenuItem.separatorItem())
        return menu.size().height

    return max(0.0, (2 * height(1) - height(2)) / 2)


def menu_point(menu: Any, anchor: Rect) -> tuple[float, float]:
    """The point to show an NSMenu at (Cocoa coordinates, y up).

    So that it touches the widget: its top at the widget's bottom, or its
    bottom at the widget's top when it doesn't fit below (a bottom bar).
    """
    primary_h = NSScreen.screens()[0].frame().size.height
    h = menu.size().height
    padding = menu_padding()
    cx, cy = anchor.center  # the display the widget is on
    for screen in NSScreen.screens():
        f, v = screen.frame(), screen.visibleFrame()
        top = primary_h - (f.origin.y + f.size.height)  # y down
        if not (f.origin.x <= cx < f.origin.x + f.size.width):
            continue
        if not (top <= cy < top + f.size.height):
            continue
        bottom = primary_h - v.origin.y  # the usable area's, y down
        room = Rect(v.origin.x, top, v.size.width, bottom - top)
        if opens_up(h, anchor, room):
            return anchor.x, primary_h - (anchor.y - h + padding)
        break
    return anchor.x, primary_h - (anchor.bottom + padding)


def spot_point(menu: Any, spot: Spot) -> tuple[float, float]:
    """The point to show an NSMenu at so that it is at `spot`."""
    size = menu.size()
    x, y = spot.place(size.width, size.height)
    primary_h = NSScreen.screens()[0].frame().size.height
    return x, primary_h - (y + menu_padding())


def pointer_point(menu: Any) -> tuple[float, float]:
    """The point to show an NSMenu at from a key: the pointer.

    Higher if the menu doesn't fit under it: macOS would cut it short, to
    scroll.
    """
    mouse = NSEvent.mouseLocation()
    h = menu.size().height
    for screen in NSScreen.screens():
        f, v = screen.frame(), screen.visibleFrame()
        if (
            f.origin.x <= mouse.x < f.origin.x + f.size.width
            and f.origin.y <= mouse.y <= f.origin.y + f.size.height
        ):
            lowest = v.origin.y + h  # y up
            highest = v.origin.y + v.size.height
            return mouse.x, min(max(mouse.y, lowest), highest)
    return mouse.x, mouse.y


def _menu(
    entries: list[Entry], target: Any, actions: list[Callable[..., Any]]
) -> Any:
    menu = NSMenu.alloc().init()
    menu.setAutoenablesItems_(False)
    for entry in entries:
        menu.addItem_(_item(entry, target, actions))
    return menu


def _key_equivalent(shortcut: str) -> tuple[str, int] | None:
    """A shortcut as NSMenuItem takes it: the key, and its modifiers' mask.

    macOS then draws it at the right, as in any app's menus. None if there is
    none, or it isn't one key.
    """
    mask = 0
    key = shortcut
    while len(key) > 1 and key[0] in MODIFIER_FLAGS:
        mask |= MODIFIER_FLAGS[key[0]]
        key = key[1:]
    if key in KEY_CHARACTERS:
        return KEY_CHARACTERS[key], mask
    if key[:1] == "F" and key[1:].isdecimal():
        return chr(0xF703 + int(key[1:])), mask  # NSF1FunctionKey, ...
    if len(key) != 1:
        return None
    # (a capital would add shift)
    return key.lower(), mask


def _item(entry: Entry, target: Any, actions: list[Callable[..., Any]]) -> Any:
    if isinstance(entry, Separator):
        return NSMenuItem.separatorItem()
    if isinstance(entry, Submenu):
        mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            entry.title, None, ""
        )
        submenu = NSMenu.alloc().init()
        submenu.setAutoenablesItems_(False)
        # one line until it opens, so macOS shows the line's arrow
        submenu.addItem_(_item(Item(EMPTY), target, actions))
        filler = _Filler.alloc().initWithEntries_target_actions_(
            entry.entries, target, actions
        )
        submenu.setDelegate_(filler)
        target.fillers.append(filler)
        mi.setSubmenu_(submenu)
        _set_icon(mi, entry)
        return mi
    if isinstance(entry, Slider):
        mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "", None, ""
        )
        w, h = SLIDER_SIZE
        view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))
        slider = NSSlider.alloc().initWithFrame_(
            NSMakeRect(SLIDER_INSET, 4, w - 2 * SLIDER_INSET, h - 8)
        )
        slider.setMinValue_(0.0)
        slider.setMaxValue_(1.0)
        slider.setDoubleValue_(entry.value)
        slider.setContinuous_(True)
        slider.setTarget_(target)
        slider.setAction_("slide:")
        slider.setTag_(len(actions))
        actions.append(entry.on_change)
        view.addSubview_(slider)
        mi.setView_(view)
        return mi
    assert isinstance(entry, Item)
    pressed = _key_equivalent(entry.shortcut)
    title = entry.title
    if entry.shortcut and pressed is None:  # not one macOS can draw
        title += f"   {entry.shortcut}"
    key, mask = pressed or ("", 0)
    mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
        title, "pick:" if entry.action else None, key
    )
    mi.setKeyEquivalentModifierMask_(mask)
    mi.setEnabled_(entry.action is not None)
    mi.setState_(
        NSControlStateValueOn if entry.checked else NSControlStateValueOff
    )
    if entry.action is not None:
        mi.setTarget_(target)
        mi.setTag_(len(actions))
        actions.append(entry.action)
    _set_icon(mi, entry)
    return mi
