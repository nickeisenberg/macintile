"""A drawn popup (`macintile.popupstyle.DrawnStyle`).

Macintile's own panel under the clicked widget.

The style lays the popup out and draws it on a `Canvas`; this module
gives it the window and the events. The panel floats above other
windows and takes the keyboard without activating macintile (the
focused app stays active). It closes on Escape, on a click outside it
(in another app, or in a bar), when another window takes the keyboard,
or after an item is picked. A click on the same widget that opened it
closes it rather than opening it again.

One popup is open at a time.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from typing import Any

import objc
from AppKit import (
    NSBackingStoreBuffered,
    NSColor,
    NSEvent,
    NSEventMaskLeftMouseDown,
    NSEventMaskOtherMouseDown,
    NSEventMaskRightMouseDown,
    NSMakeRect,
    NSPanel,
    NSPopUpMenuWindowLevel,
    NSScreen,
    NSTrackingActiveAlways,
    NSTrackingArea,
    NSTrackingInVisibleRect,
    NSTrackingMouseMoved,
    NSView,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorMoveToActiveSpace,
    NSWindowCollectionBehaviorTransient,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)

from macintile.geometry import Rect
from macintile.native import runloop
from macintile.native.canvas import NativeCanvas, measure
from macintile.popup import Entry, Submenu, contents
from macintile.popupstyle.base import (
    Controller,
    DrawnStyle,
    Effect,
    Spot,
    place,
    place_beside,
)

log = logging.getLogger(__name__)

JUST_CLOSED = 0.3  # seconds: a click on its widget this soon after closing
HOVER_OPEN = 0.2  # seconds on a submenu's line before it opens
EDGE_ROOM = 8.0  # points kept free at a display's edges by a tall popup
LINE_SCROLL = 16.0  # points a mouse wheel's notch scrolls
KEYS = {
    126: "up",
    125: "down",
    123: "left",
    124: "right",
    36: "return",
    76: "return",  # the keypad's Enter
    49: "return",  # space
    53: "escape",
}
CLICKS = (
    NSEventMaskLeftMouseDown
    | NSEventMaskRightMouseDown
    | NSEventMaskOtherMouseDown
)

# -- the window ------------------------------------------------------------


class _PopupPanel(NSPanel):
    """A borderless panel that can take the keyboard.

    Borderless windows can't by default. When it loses the keyboard and none of
    its popup's other panels (submenus, the menu they opened from) has it, the
    popup closes.
    """

    popup: Any = None  # the _Popup it shows

    def canBecomeKeyWindow(self) -> bool:
        return True

    def resignKeyWindow(self) -> None:
        objc.super(_PopupPanel, self).resignKeyWindow()
        popup = self.popup
        if popup is not None:
            runloop.call_soon(popup.root.check_focus)


class _PopupView(NSView):
    """Draws the popup through its style.

    And passes events to its controller.
    """

    def initWithFrame_(self, frame: Any) -> Any:
        self = objc.super(_PopupView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.popup: Any = None
        area = NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
            frame,
            NSTrackingMouseMoved
            | NSTrackingActiveAlways
            | NSTrackingInVisibleRect,
            self,
            None,
        )
        self.addTrackingArea_(area)
        return self

    def isFlipped(self) -> bool:
        return True

    def acceptsFirstResponder(self) -> bool:
        return True

    def acceptsFirstMouse_(self, event: Any) -> bool:
        return True

    def drawRect_(self, rect: Any) -> None:
        if self.popup is not None:
            self.popup.draw()

    @objc.python_method
    def _point(self, event: Any) -> tuple[float, float]:
        p = self.convertPoint_fromView_(event.locationInWindow(), None)
        return p.x, p.y

    @objc.python_method
    def _send(self, method: str, *args: Any) -> None:
        """Pass an event to the controller; apply what it asks."""
        popup = self.popup
        if popup is not None:
            effect = getattr(popup.controller, method)(*args)
            popup.apply(effect, keyboard=method == "key")

    def mouseMoved_(self, event: Any) -> None:
        self._send("hover", *self._point(event))

    def mouseDown_(self, event: Any) -> None:
        self._send("press", *self._point(event))

    def mouseDragged_(self, event: Any) -> None:
        self._send("drag", *self._point(event))

    def mouseUp_(self, event: Any) -> None:
        self._send("release")

    def scrollWheel_(self, event: Any) -> None:
        dy = event.scrollingDeltaY()
        if not event.hasPreciseScrollingDeltas():  # a wheel: lines
            dy *= LINE_SCROLL
        self._send("scroll_by", -dy)

    def keyDown_(self, event: Any) -> None:
        name = KEYS.get(event.keyCode())
        if name is not None:
            self._send("key", name)


def _primary_h() -> float:
    return NSScreen.screens()[0].frame().size.height


def _y_down(r: Any, primary_h: float) -> Rect:
    return Rect(
        r.origin.x,
        primary_h - (r.origin.y + r.size.height),
        r.size.width,
        r.size.height,
    )


def screen_at(x: float, y: float) -> Rect | None:
    """Where a popup may go on the display holding a point.

    In screen coordinates, y down: clear of the Dock, but from the display's
    top (the bar sits where the menu bar is).
    """
    primary_h = _primary_h()
    for screen in NSScreen.screens():
        whole = _y_down(screen.frame(), primary_h)
        if whole.x <= x < whole.right and whole.y <= y < whole.bottom:
            usable = _y_down(screen.visibleFrame(), primary_h)
            return Rect(usable.x, whole.y, usable.w, usable.bottom - whole.y)
    return None


class _Popup:
    """One open popup: the menu, or a submenu of it.

    The first (`root`) holds the click monitors; closing it closes them all.

    Args:
        style: How it looks.
        entries: Its lines.
        anchor: The widget it opens under, in screen coordinates. None: at the
            pointer.
        parent: The menu it opened from. None: it is the menu.
        index: The line of `parent` it opened from.
        owner: The widget whose click opened it.
        spot: Where it goes, in place of the widget or the pointer.
    """

    def __init__(
        self,
        style: DrawnStyle,
        entries: Sequence[Entry],
        anchor: Rect | None,
        parent: _Popup | None = None,
        index: int | None = None,
        owner: object = None,
        spot: Spot | None = None,
    ) -> None:
        self.style = style
        self.entries = list(entries)
        self.anchor = anchor
        self.owner = owner  # the widget whose click opened it
        self.parent = parent
        self.index = index
        self.root: _Popup = parent.root if parent is not None else self
        self.depth: int = parent.depth + 1 if parent is not None else 0
        # the style as given: each submenu's is made from it
        self.style_at_root: DrawnStyle = (
            parent.style_at_root if parent is not None else style
        )
        self.child: _Popup | None = None
        self.layout = style.layout(self.entries, measure)
        self.closed = False
        self._monitors: list[Any] = []
        self._pending: int | None = None  # a submenu about to open

        # where it goes, and how much of it fits: a popup taller than its
        # display shows what fits and scrolls
        w, h = self.layout.w, self.layout.h
        if parent is not None and index is not None:
            row = next(r.rect for r in parent.layout.rows if r.index == index)
            f = parent.frame
            row_y = f.y + row.y - parent.controller.state.scroll
            row_on_screen = Rect(f.x + row.x, row_y, row.w, row.h)
            rows = self.layout.rows
            first = rows[0].rect.y if rows else 0.0
            last = self.layout.h - rows[-1].rect.bottom if rows else 0.0
            screen = screen_at(f.x, f.y)
            top = self.root
            if (
                screen is not None
                and top.anchor is not None
                and top.frame.bottom <= top.anchor.y
            ):  # the menu opened up from a bottom bar: keep off the bar
                screen = Rect(
                    screen.x, screen.y, screen.w, top.anchor.y - screen.y
                )
            if screen is not None:
                h = min(h, screen.h - 2 * EDGE_ROOM)
            x, y = place_beside((w, h), f, row_on_screen, first, screen, last)
        elif spot is not None:
            h = min(h, spot.room.h - 2 * EDGE_ROOM)
            x, y = spot.place(w, h)
        else:
            mouse = NSEvent.mouseLocation()
            pointer = (mouse.x, _primary_h() - mouse.y)
            # the display the widget is on: its middle, as its bottom edge
            # is the display's bottom edge on a bottom bar (outside it)
            at = anchor.center if anchor is not None else pointer
            screen = screen_at(*at)
            if screen is not None:
                room = screen.h - 2 * EDGE_ROOM
                if anchor is not None:  # down from the widget, or up
                    below = screen.bottom - anchor.bottom
                    above = anchor.y - screen.y
                    room = max(below, above) - EDGE_ROOM
                h = min(h, room)
            x, y = place((w, h), anchor, pointer, screen)
        self.frame = Rect(x, y, w, h)
        self.controller = Controller(
            self.entries, self.layout, child=parent is not None, visible_h=h
        )

        panel = (
            _PopupPanel.alloc().initWithContentRect_styleMask_backing_defer_(
                NSMakeRect(x, _primary_h() - y - h, w, h),
                NSWindowStyleMaskBorderless
                | NSWindowStyleMaskNonactivatingPanel,
                NSBackingStoreBuffered,
                False,
            )
        )
        panel.setLevel_(NSPopUpMenuWindowLevel)
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(False)  # a style draws its own
        panel.setHidesOnDeactivate_(False)
        panel.setReleasedWhenClosed_(False)
        panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorMoveToActiveSpace
            | NSWindowCollectionBehaviorTransient
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        view = _PopupView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))
        view.popup = self
        panel.setContentView_(view)
        panel.popup = self
        self.panel = panel
        self.view = view

    def open(self) -> None:
        self._take_keyboard()
        if self.parent is None:
            self._monitors = [
                NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                    CLICKS, lambda event: self.close(by_click=True)
                ),
                NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
                    CLICKS, self._local_click
                ),
            ]

    def _take_keyboard(self) -> None:
        self.panel.makeKeyAndOrderFront_(None)
        self.panel.makeFirstResponder_(self.view)

    def chain(self) -> list[_Popup]:
        """The open popups from the root down to the last submenu."""
        out: list[_Popup] = []
        p: _Popup | None = self.root
        while p is not None:
            out.append(p)
            p = p.child
        return out

    def _local_click(self, event: Any) -> Any:
        """A click in one of macintile's windows.

        Outside the popups (a bar), it closes them, and the click goes on to
        that window.
        """
        if not any(event.window() is p.panel for p in self.chain()):
            self.close(by_click=True)
        return event

    def check_focus(self) -> None:
        """Close the popups if none of them has the keyboard any more.

        Another window took it.
        """
        if not self.closed and not any(
            p.panel.isKeyWindow() for p in self.chain()
        ):
            self.close()

    def draw(self) -> None:
        try:
            state = self.controller.state
            self.style.draw(
                NativeCanvas(state.scroll), self.entries, self.layout, state
            )
        except Exception:
            log.exception("%s failed to draw", type(self.style).__name__)

    def apply(self, effect: Effect, keyboard: bool = False) -> None:
        if effect.redraw:
            self.view.setNeedsDisplay_(True)
        if effect.close:
            self.close()
        if effect.back:
            self._back()
        if effect.close_child:
            self._close_child()
        if effect.open is not None:
            if effect.delay:  # the pointer may be passing over it
                if self._pending != effect.open:
                    self._pending = effect.open
                    runloop.call_later(HOVER_OPEN, self._hovered, effect.open)
            else:
                self._open_child(effect.open, keyboard)
        if effect.run is not None:
            if effect.close:  # after the popup is gone, as a menu does
                runloop.call_soon(_run, effect.run)
            else:
                _run(effect.run)

    def _hovered(self, index: int) -> None:
        self._pending = None
        if not self.closed and self.controller.state.selected == index:
            self._open_child(index, keyboard=False)

    def _open_child(self, index: int, keyboard: bool) -> None:
        """Open the submenu of line `index` beside it.

        From the keyboard, with its first line selected.
        """
        child = self.child
        if child is None or child.index != index:
            self._close_child()
            entry = self.entries[index]
            if not isinstance(entry, Submenu):
                return
            lines = contents(entry.entries)  # filled now, as it opens
            style = self.style_at_root.at_depth(self.depth + 1)
            child = _Popup(style, lines, None, self, index)
            self.child = child
            self.controller.child_open = True
            child.open()
        else:
            child._take_keyboard()
        if keyboard:
            child.controller.select_first()
            child.view.setNeedsDisplay_(True)

    def _close_child(self) -> None:
        if self.child is not None:
            self.child._dispose()
            self.child = None
            self.controller.child_open = False
            self._take_keyboard()

    def _back(self) -> None:
        """Close this submenu: back to the menu it opened from."""
        if self.parent is not None:
            self.parent._close_child()

    def _dispose(self) -> None:
        """Take this popup and its submenus off screen."""
        if self.child is not None:
            self.child._dispose()
            self.child = None
        self.closed = True
        self.panel.popup = None
        self.view.popup = None
        self.panel.orderOut_(None)

    def close(self, by_click: bool = False) -> None:
        """Close every popup of the chain.

        Args:
            by_click: A click outside them did (on their widget, it must not
                open them again).
        """
        global _open, _closed
        root = self.root
        if root.closed:
            return
        for m in root._monitors:
            NSEvent.removeMonitor_(m)
        root._monitors = []
        root._dispose()
        if _open is root:
            _open = None
        if by_click:
            _closed = (root.owner, time.monotonic())


def _run(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except Exception:
        log.exception("a popup menu's action failed")


_open: _Popup | None = None
# the widget whose popup a click outside it last closed, and when
_closed: tuple[object, float] = (None, 0.0)


def show(
    style: DrawnStyle,
    entries: Sequence[Entry],
    anchor: Rect | None,
    owner: object = None,
    spot: Spot | None = None,
) -> None:
    """Open a drawn popup.

    Args:
        style: How it looks.
        entries: Its lines.
        anchor: The widget to open under, in screen coordinates. None: at the
            pointer.
        owner: The clicked widget (or the widget and its clicked piece,
            compared by equality), or the pressed key: a click on it, or a
            press, while its popup is open only closes it. So does a click
            that just closed it.
        spot: Where to open, in place of the widget or the pointer.
    """
    global _open
    if _open is not None:
        same = owner is not None and _open.owner == owner
        _open.close()
        if same:
            return
    elif closing_click(owner, *_closed):
        return
    popup = _Popup(style.at_depth(0), entries, anchor, owner=owner, spot=spot)
    _open = popup
    popup.open()


def close() -> None:
    """Close the drawn popup that is open, if one is."""
    if _open is not None:
        _open.close()


def closing_click(
    owner: object,
    closed_owner: object,
    closed_at: float,
    now: float | None = None,
) -> bool:
    """Whether a click on the widget `owner` just closed its popup.

    A click outside the popup closes it before the bar sees the click.
    """
    now = time.monotonic() if now is None else now
    return (
        owner is not None
        and closed_owner == owner
        and now - closed_at < JUST_CLOSED
    )
