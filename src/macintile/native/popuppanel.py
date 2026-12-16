"""A drawn popup (``macintile.popupstyle.DrawnStyle``): macintile's own
panel under the clicked widget.

The style lays the popup out and draws it on a ``Canvas``; this module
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
    NSBezierPath,
    NSColor,
    NSEvent,
    NSEventMaskLeftMouseDown,
    NSEventMaskOtherMouseDown,
    NSEventMaskRightMouseDown,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSMakeRect,
    NSMutableAttributedString,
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

from macintile.color import RGBA
from macintile.geometry import Rect
from macintile.native import runloop
from macintile.popup import Entry
from macintile.popupstyle.base import Controller, DrawnStyle, Effect, place

log = logging.getLogger(__name__)

JUST_CLOSED = 0.3  # seconds: a click on its widget this soon after closing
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

# -- drawing ---------------------------------------------------------------

_fonts: dict[tuple[str | None, float], Any] = {}


def _font(name: str | None, size: float) -> Any:
    key = (name, size)
    font = _fonts.get(key)
    if font is None:
        if name is not None:
            font = NSFont.fontWithName_size_(name, size)
            if font is None:
                log.warning(
                    "popup: no font named %r; using the system's", name
                )
        if font is None:
            font = NSFont.systemFontOfSize_(size)
        _fonts[key] = font
    return font


def _string(text: str, rgba: RGBA, font: str | None, size: float) -> Any:
    return NSMutableAttributedString.alloc().initWithString_attributes_(
        text,
        {
            NSFontAttributeName: _font(font, size),
            NSForegroundColorAttributeName: _colour(rgba),
        },
    )


def _colour(rgba: RGBA) -> Any:
    return NSColor.colorWithSRGBRed_green_blue_alpha_(*rgba)


def measure(text: str, font: str | None, size: float) -> tuple[float, float]:
    s = _string(text or " ", (0, 0, 0, 1), font, size).size()
    return (s.width if text else 0.0), s.height


class _Canvas:
    """``popupstyle.Canvas`` on the view being drawn (y down)."""

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: RGBA,
        font: str | None,
        size: float,
    ) -> None:
        _string(s, color, font, size).drawAtPoint_((x, y))

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        radius: float = 0,
    ) -> None:
        _colour(color).set()
        r = NSMakeRect(x, y, w, h)
        if radius > 0:
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                r, radius, radius
            ).fill()
        else:
            NSBezierPath.fillRect_(r)

    def frame(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        width: float = 1,
        radius: float = 0,
    ) -> None:
        _colour(color).set()
        half = width / 2
        r = NSMakeRect(x + half, y + half, w - width, h - width)
        if radius > 0:
            path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                r, radius, radius
            )
        else:
            path = NSBezierPath.bezierPathWithRect_(r)
        path.setLineWidth_(width)
        path.stroke()

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: RGBA,
        width: float = 1,
    ) -> None:
        _colour(color).set()
        path = NSBezierPath.bezierPath()
        path.moveToPoint_((x1, y1))
        path.lineToPoint_((x2, y2))
        path.setLineWidth_(width)
        path.stroke()

    def measure(
        self, s: str, font: str | None, size: float
    ) -> tuple[float, float]:
        return measure(s, font, size)


# -- the window ------------------------------------------------------------


class _PopupPanel(NSPanel):
    """A borderless panel that can take the keyboard (borderless windows
    can't by default) and closes its popup when it loses it."""

    popup: Any = None  # the _Popup it shows

    def canBecomeKeyWindow(self) -> bool:
        return True

    def resignKeyWindow(self) -> None:
        objc.super(_PopupPanel, self).resignKeyWindow()
        popup = self.popup
        if popup is not None:
            runloop.call_soon(popup.close)


class _PopupView(NSView):
    """Draws the popup through its style and passes events to its
    controller."""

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
            popup.apply(getattr(popup.controller, method)(*args))

    def mouseMoved_(self, event: Any) -> None:
        self._send("hover", *self._point(event))

    def mouseDown_(self, event: Any) -> None:
        self._send("press", *self._point(event))

    def mouseDragged_(self, event: Any) -> None:
        self._send("drag", *self._point(event))

    def mouseUp_(self, event: Any) -> None:
        self._send("release")

    def keyDown_(self, event: Any) -> None:
        name = KEYS.get(event.keyCode())
        if name is not None:
            self._send("key", name)


def _primary_h() -> float:
    return NSScreen.screens()[0].frame().size.height


def _screen_at(x: float, y: float) -> Rect | None:
    """The display (screen coordinates, y down) holding a point."""
    primary_h = _primary_h()
    for screen in NSScreen.screens():
        f = screen.frame()
        r = Rect(
            f.origin.x,
            primary_h - (f.origin.y + f.size.height),
            f.size.width,
            f.size.height,
        )
        if r.x <= x < r.right and r.y <= y < r.bottom:
            return r
    return None


class _Popup:
    def __init__(
        self, style: DrawnStyle, entries: Sequence[Entry], anchor: Rect | None
    ) -> None:
        self.style = style
        self.entries = list(entries)
        self.anchor = anchor
        self.layout = style.layout(self.entries, measure)
        self.controller = Controller(self.entries, self.layout)
        self.closed = False
        self._monitors: list[Any] = []

        w, h = self.layout.w, self.layout.h
        mouse = NSEvent.mouseLocation()
        pointer = (mouse.x, _primary_h() - mouse.y)
        at = (anchor.x, anchor.bottom) if anchor is not None else pointer
        x, y = place((w, h), anchor, pointer, _screen_at(*at))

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
        self.panel.makeKeyAndOrderFront_(None)
        self.panel.makeFirstResponder_(self.view)
        self._monitors = [
            NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                CLICKS, lambda event: self.close()
            ),
            NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
                CLICKS, self._local_click
            ),
        ]

    def _local_click(self, event: Any) -> Any:
        """A click in one of macintile's windows: outside the popup (a
        bar), it closes it, and the click goes on to that window."""
        if event.window() is not self.panel:
            self.close()
        return event

    def draw(self) -> None:
        try:
            self.style.draw(
                _Canvas(), self.entries, self.layout, self.controller.state
            )
        except Exception:
            log.exception("%s failed to draw", type(self.style).__name__)

    def apply(self, effect: Effect) -> None:
        if effect.redraw:
            self.view.setNeedsDisplay_(True)
        if effect.close:
            self.close()
        if effect.run is not None:
            if effect.close:  # after the popup is gone, as a menu does
                runloop.call_soon(_run, effect.run)
            else:
                _run(effect.run)

    def close(self) -> None:
        global _open, _closed
        if self.closed:
            return
        self.closed = True
        for m in self._monitors:
            NSEvent.removeMonitor_(m)
        self._monitors = []
        self.panel.popup = None
        self.view.popup = None
        self.panel.orderOut_(None)
        if _open is self:
            _open = None
        _closed = (self.anchor, time.monotonic())


def _run(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except Exception:
        log.exception("a popup menu's action failed")


_open: _Popup | None = None
_closed: tuple[Rect | None, float] = (None, 0.0)  # its anchor, when


def show(
    style: DrawnStyle, entries: Sequence[Entry], anchor: Rect | None
) -> None:
    """Open a popup drawn by ``style`` under ``anchor`` (the widget, in
    screen coordinates; None: at the pointer). A click on the widget
    whose popup is open, or just closed by that click, only closes it."""
    global _open
    if _open is not None:
        same = anchor is not None and _open.anchor == anchor
        _open.close()
        if same:
            return
    elif anchor is not None and closing_click(anchor, *_closed):
        return
    popup = _Popup(style, entries, anchor)
    _open = popup
    popup.open()


def closing_click(
    anchor: Rect,
    closed_anchor: Rect | None,
    closed_at: float,
    now: float | None = None,
) -> bool:
    """Whether a click on the widget at ``anchor`` is the one that just
    closed its popup (the click closes it before the bar sees it)."""
    now = time.monotonic() if now is None else now
    return closed_anchor == anchor and now - closed_at < JUST_CLOSED
