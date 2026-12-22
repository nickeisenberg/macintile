"""Menu bar indicator showing the groups and layout.

E.g. `1 (2) 3 4 5 6  columns`; the text and colours come from
`macintile.status`.

macOS draws a status item in every display's menu bar, with the same text
on each. To show each display only its own screen's text, the item's title
stays empty: it only holds the menu and reserves room in the menu bar. Over
that room, on each display, sits a small window of our own (click-through,
so clicks still open the menu) with that display's text.

Each display's menu bar lays its items out on its own (the notch, and items
that show on only some displays, shift them), so the item's spot is looked
up on every display: since macOS 26 each display has its own window for it
(owned by Control Center), found in the window list by its width. Where none
is found, the spot on the item's own display, measured from the right edge,
is used.

When the displays share one menu bar ("Displays have separate Spaces" off),
or there is only one display, the item shows the text itself.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Any

import objc
import Quartz
from AppKit import (
    NSBackingStoreBuffered,
    NSColor,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSMutableAttributedString,
    NSNotificationCenter,
    NSObject,
    NSPanel,
    NSScreen,
    NSStatusBar,
    NSStatusWindowLevel,
    NSTextField,
    NSVariableStatusItemLength,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorStationary,
    NSWindowDidMoveNotification,
    NSWindowDidResizeNotification,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)

from macintile.geometry import Rect
from macintile.status import Segment

log = logging.getLogger(__name__)

PAD = 8  # room left and right of the text, in points
SETTLE = 0.3  # seconds to wait for the menu bars to lay out again


class _MenuTarget(NSObject):
    def initWithActions_(self, actions: dict[str, Callable[[], None]]):
        self = objc.super(_MenuTarget, self).init()
        if self is None:
            return None
        self.actions = actions
        return self

    @objc.python_method
    def _run(self, name: str) -> None:
        try:
            self.actions[name]()
        except Exception:
            log.exception("menu action %s failed", name)

    def retile_(self, sender: Any) -> None:
        self._run("retile")

    def reload_(self, sender: Any) -> None:
        self._run("reload")

    def quit_(self, sender: Any) -> None:
        self._run("quit")

    def itemMoved_(self, note: Any) -> None:
        self._run("place")
        # other displays' menu bars may move the item after this one does
        self.place_later()

    @objc.python_method
    def place_later(self) -> None:
        """Place the labels again once the menu bars have settled."""
        NSObject.cancelPreviousPerformRequestsWithTarget_selector_object_(
            self, "placeAgain:", None
        )
        self.performSelector_withObject_afterDelay_(
            "placeAgain:", None, SETTLE
        )

    def placeAgain_(self, arg: Any) -> None:
        self._run("place")


def _attributed(segments: Sequence[Segment]) -> Any:
    """The segments as menu bar text, each in its own colour."""
    font = NSFont.menuBarFontOfSize_(0)
    out = NSMutableAttributedString.alloc().init()
    for seg in segments:
        attrs = {
            NSFontAttributeName: font,
            NSForegroundColorAttributeName: (
                NSColor.colorWithSRGBRed_green_blue_alpha_(*seg.color)
            ),
        }
        part = NSMutableAttributedString.alloc().initWithString_attributes_(
            seg.text, attrs
        )
        out.appendAttributedString_(part)
    return out


class _Label:
    """A click-through text window over one display's menu bar."""

    def __init__(self) -> None:
        panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 10, 10),
            NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered,
            False,
        )
        panel.setLevel_(NSStatusWindowLevel + 1)  # over the status items
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(False)
        panel.setIgnoresMouseEvents_(True)
        panel.setReleasedWhenClosed_(False)
        panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        field = NSTextField.labelWithString_("")
        panel.contentView().addSubview_(field)
        self.panel = panel
        self.field = field
        self.segments: list[Segment] = []

    def set_text(self, segments: Sequence[Segment]) -> float:
        """Set the text; returns its width."""
        if list(segments) != self.segments:
            self.segments = list(segments)
            self.field.setAttributedStringValue_(_attributed(segments))
            self.field.sizeToFit()
        return self.field.frame().size.width

    def show(self, x: float, y: float, w: float, h: float) -> None:
        """Show at an AppKit rect, the text centred in it."""
        self.panel.setFrame_display_(NSMakeRect(x, y, w, h), True)
        size = self.field.frame().size
        self.field.setFrameOrigin_(
            ((w - size.width) / 2, (h - size.height) / 2)
        )
        self.panel.orderFrontRegardless()

    def hide(self) -> None:
        self.panel.orderOut_(None)


def _status_windows(width: float) -> list[Rect]:
    """On-screen status item windows `width` wide.

    In Accessibility coordinates.
    """
    infos = Quartz.CGWindowListCopyWindowInfo(
        Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID
    )
    out: list[Rect] = []
    for info in infos or ():
        if info.get("kCGWindowLayer") != NSStatusWindowLevel:
            continue
        b = info.get("kCGWindowBounds") or {}
        r = Rect(
            b.get("X", 0), b.get("Y", 0), b.get("Width", 0), b.get("Height", 0)
        )
        if abs(r.w - width) <= 1:
            out.append(r)
    return out


def _appkit_screen(frame: Rect) -> Any:
    """The NSScreen whose frame is `frame` (Accessibility coordinates)."""
    screens = list(NSScreen.screens())
    if not screens:
        return None
    primary_h = screens[0].frame().size.height
    for s in screens:
        f = s.frame()
        r = Rect(
            f.origin.x,
            primary_h - (f.origin.y + f.size.height),
            f.size.width,
            f.size.height,
        )
        if r.close_to(frame):
            return s
    return None


class StatusBar:
    """The `screen_indicator` item in the macOS menu bar, and its menu.

    The menu has Retile, Reload config and Quit.
    """

    def __init__(
        self,
        retile: Callable[[], None],
        reload: Callable[[], None],
        quit: Callable[[], None],
    ) -> None:
        target = _MenuTarget.alloc().initWithActions_(
            {
                "retile": retile,
                "reload": reload,
                "quit": quit,
                "place": self._place,
            }
        )
        assert target is not None
        self._target = target
        self.item = NSStatusBar.systemStatusBar().statusItemWithLength_(
            NSVariableStatusItemLength
        )
        menu = NSMenu.alloc().init()
        for title, action in (
            ("Retile", "retile:"),
            ("Reload config", "reload:"),
            ("Quit macintile", "quit:"),
        ):
            mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                title, action, ""
            )
            mi.setTarget_(self._target)
            menu.addItem_(mi)
        self.item.setMenu_(menu)
        self._shared: list[Segment] | None = None  # the item's own text
        self._labels: list[_Label] = []
        self._frames: list[Rect] = []
        self._watched: Any = None  # the status item's window, once seen

    def set_text(
        self,
        combined: Sequence[Segment],
        per_screen: Sequence[tuple[Rect, Sequence[Segment]]],
    ) -> None:
        """`combined` for a single menu bar.

        Else (display frame, text) for each display, each shown only in that
        display's menu bar.
        """
        if len(per_screen) < 2 or not NSScreen.screensHaveSeparateSpaces():
            for label in self._labels:
                label.hide()
            self.item.setLength_(NSVariableStatusItemLength)
            self._set_title(list(combined))
            return
        was_shared = self._shared is not None
        self._set_title(None)
        while len(self._labels) < len(per_screen):
            self._labels.append(_Label())
        for label in self._labels[len(per_screen) :]:
            label.hide()
        widths = [
            label.set_text(text)
            for label, (_, text) in zip(self._labels, per_screen, strict=False)
        ]
        frames = [frame for frame, _ in per_screen]
        moved = frames != self._frames or was_shared
        self._frames = frames
        self.item.setLength_(max(widths) + 2 * PAD)
        self._place()
        if moved:
            # displays came or went (or the item only now gave up its
            # title): their menu bars lay the item out again a moment
            # later, without the item's own window necessarily moving
            self._target.place_later()

    def _set_title(self, title: list[Segment] | None) -> None:
        """Show `title` in the item itself, or nothing (None)."""
        if title == self._shared:
            return
        self._shared = title
        button = self.item.button()
        if title is None:
            button.setTitle_("")
        else:
            button.setAttributedTitle_(_attributed(title))

    def _place(self) -> None:
        """Put each display's label over the status item's spot there."""
        if self._shared is not None or not self._frames:
            return
        window = self.item.button().window()
        home = window.screen() if window is not None else None
        if window is None or home is None:
            for label in self._labels:
                label.hide()
            return
        self._watch(window)
        item = window.frame()
        hf = home.frame()
        # where the item sits on its own display, from the right edge
        right = hf.origin.x + hf.size.width - (item.origin.x + item.size.width)
        width = item.size.width
        found = _status_windows(width)
        primary_h = NSScreen.screens()[0].frame().size.height
        for label, frame in zip(self._labels, self._frames, strict=False):
            screen = _appkit_screen(frame)
            if screen is None:
                label.hide()
                continue
            f = screen.frame()
            top = f.origin.y + f.size.height
            vf = screen.visibleFrame()
            bar = top - (vf.origin.y + vf.size.height)
            if bar <= 0:  # menu bar hidden on this display
                label.hide()
                continue
            x = f.origin.x + f.size.width - right - width
            # this display's own window for the item, the nearest if several
            here = [
                r
                for r in found
                if abs(r.y - frame.y) <= 1
                and frame.x <= r.x
                and r.x + r.w <= frame.x + frame.w + 1
            ]
            if here:
                r = min(here, key=lambda r: abs(r.x - x))
                label.show(r.x, primary_h - (r.y + r.h), r.w, r.h)
            else:
                label.show(x, top - bar, width, bar)

    def remove(self) -> None:
        """Take the item and its labels out of the menu bar for good."""
        self._stop_watching()
        for label in self._labels:
            label.hide()
        self._labels = []
        NSStatusBar.systemStatusBar().removeStatusItem_(self.item)

    def _stop_watching(self) -> None:
        if self._watched is not None:
            NSNotificationCenter.defaultCenter().removeObserver_name_object_(
                self._target, None, self._watched
            )
            self._watched = None

    def _watch(self, window: Any) -> None:
        """Re-place the labels whenever the status item moves.

        Other items come and go, or its length changes.
        """
        if window is self._watched:
            return
        self._stop_watching()
        center = NSNotificationCenter.defaultCenter()
        for name in (
            NSWindowDidMoveNotification,
            NSWindowDidResizeNotification,
        ):
            center.addObserver_selector_name_object_(
                self._target, "itemMoved:", name, window
            )
        self._watched = window
