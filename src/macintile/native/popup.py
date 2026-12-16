"""A widget's popup menu (``macintile.popup``), drawn as a standard menu
under the widget (over it, on a bottom bar)."""

from __future__ import annotations

import logging
from collections.abc import Callable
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
from macintile.popup import Entry, Item, Separator, Slider, Submenu
from macintile.popupstyle.base import opens_up

log = logging.getLogger(__name__)

SLIDER_SIZE = (240, 30)  # points, the slider's line of the menu
SLIDER_INSET = 18  # points left and right of it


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


def show(entries: list[Entry], anchor: Rect | None) -> None:
    """Show the menu with its top-left at the widget's bottom-left (at the
    pointer without one; over the widget if it doesn't fit under it);
    returns once it closes."""
    actions: list[Callable[..., Any]] = []
    target = _Target.alloc().initWithActions_(actions)
    menu = _menu(entries, target, actions)
    if anchor is not None:
        point = menu_point(menu, anchor)
    else:
        mouse = NSEvent.mouseLocation()
        point = (mouse.x, mouse.y)
    menu.popUpMenuPositioningItem_atLocation_inView_(None, point, None)


def menu_point(menu: Any, anchor: Rect) -> tuple[float, float]:
    """Where an NSMenu's top-left goes (Cocoa coordinates, y up): at the
    widget's bottom-left, or its top-left with the menu over it when it
    doesn't fit below (a bottom bar)."""
    primary_h = NSScreen.screens()[0].frame().size.height
    h = menu.size().height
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
            return anchor.x, primary_h - (anchor.y - h)
        break
    return anchor.x, primary_h - anchor.bottom


def _menu(
    entries: list[Entry], target: Any, actions: list[Callable[..., Any]]
) -> Any:
    menu = NSMenu.alloc().init()
    menu.setAutoenablesItems_(False)
    for entry in entries:
        menu.addItem_(_item(entry, target, actions))
    return menu


def _item(entry: Entry, target: Any, actions: list[Callable[..., Any]]) -> Any:
    if isinstance(entry, Separator):
        return NSMenuItem.separatorItem()
    if isinstance(entry, Submenu):
        mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            entry.title, None, ""
        )
        mi.setSubmenu_(_menu(entry.entries, target, actions))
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
    mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
        entry.title, "pick:" if entry.action else None, ""
    )
    mi.setEnabled_(entry.action is not None)
    mi.setState_(
        NSControlStateValueOn if entry.checked else NSControlStateValueOff
    )
    if entry.action is not None:
        mi.setTarget_(target)
        mi.setTag_(len(actions))
        actions.append(entry.action)
    return mi
