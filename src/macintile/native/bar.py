"""A bar's window.

A borderless panel across the top of a display that draws text and boxes and
reports clicks.

It sits on every Space, above other windows and the system menu bar
(with that set to hide, it comes down when the pointer reaches the top,
where the bar is; `set_hidden` lets it through). It takes clicks but
never focus: clicking it leaves the focused
window focused. What it draws comes laid out already (`bar.layout`);
`measure` gives the text widths that layout needs.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Any, NamedTuple

import objc
from AppKit import (
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSGraphicsContext,
    NSMainMenuWindowLevel,
    NSMakeRect,
    NSPanel,
    NSScreen,
    NSView,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorStationary,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)

from macintile.canvas import Op, replay
from macintile.color import RGBA
from macintile.decoration import Area
from macintile.geometry import Rect
from macintile.native import image as images
from macintile.native.canvas import NativeCanvas, colour, string
from macintile.widget.base import Icon

log = logging.getLogger(__name__)


class Text(NamedTuple):
    x: float
    text: str
    color: RGBA
    font: str | None
    size: float
    bold: bool = False


class Image(NamedTuple):
    x: float
    icon: Icon


class Fill(NamedTuple):
    x: float
    w: float
    color: RGBA
    height: float = 1.0  # of the bar's height, centred
    clip: tuple[Area, ...] = ()  # kept inside all of these (a pill's)


def measure(
    text: str, font: str | None, size: float, bold: bool = False
) -> float:
    """The width `text` takes, drawn in the bar."""
    if not text:
        return 0.0
    return string(text, (0, 0, 0, 1), font, size, bold).size().width


def _fill(rgba: RGBA, x: float, y: float, w: float, h: float) -> None:
    colour(rgba).set()
    NSBezierPath.fillRect_(NSMakeRect(x, y, w, h))


def _clipped_fill(
    rgba: RGBA, x: float, y: float, w: float, h: float, clip: Sequence[Area]
) -> None:
    """A fill kept inside every area of `clip`."""
    if not clip:
        _fill(rgba, x, y, w, h)
        return
    NSGraphicsContext.saveGraphicsState()
    for area in clip:
        r = area.rect
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(r.x, r.y, r.w, r.h), area.radius, area.radius
        ).addClip()
    _fill(rgba, x, y, w, h)
    NSGraphicsContext.restoreGraphicsState()


class Shape(NamedTuple):
    """A floating, rounded or outlined bar.

    Attributes:
        spans: One piece per span: (x from, x to).
        inset: Points in from the window's top and bottom.
        radius: How round its corners are.
        border: Its outline's colour, or None.
        border_width: Its outline's width.
    """

    spans: tuple[tuple[float, float], ...]
    inset: float
    radius: float
    border: RGBA | None
    border_width: float


class _BarView(NSView):
    """Draws the bar (y down, like the layout) and passes clicks on."""

    def initWithFrame_(self, frame: Any) -> Any:
        self = objc.super(_BarView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.background: RGBA = (0, 0, 0, 1)
        self.shapes: list[Op] = []  # decorations under the fills
        self.overlays: list[Op] = []  # and over them
        self.fills: list[Fill] = []
        self.texts: list[Text] = []
        self.images: list[Image] = []
        self.shape: Shape | None = None
        self.on_click: Callable[[float, int], None] | None = None
        return self

    def isFlipped(self) -> bool:
        return True

    def acceptsFirstMouse_(self, event: Any) -> bool:
        return True  # a click acts at once, without first focusing us

    def drawRect_(self, rect: Any) -> None:
        full = self.bounds().size.height
        shape = self.shape
        top = shape.inset if shape is not None else 0.0
        h = full - 2 * top
        pieces = self._pieces(shape, top, h)
        if pieces is None:
            _fill(self.background, 0, 0, self.bounds().size.width, full)
        else:
            colour(self.background).set()
            for p in pieces:
                p.fill()
            NSGraphicsContext.saveGraphicsState()
            clip = NSBezierPath.bezierPath()
            for p in pieces:
                clip.appendBezierPath_(p)
            clip.addClip()  # widgets' backgrounds keep to the corners
        self._replay(self.shapes)
        for f in self.fills:
            fh = h * f.height
            _clipped_fill(f.color, f.x, top + (h - fh) / 2, f.w, fh, f.clip)
        self._replay(self.overlays)
        for t in self.texts:
            s = string(t.text, t.color, t.font, t.size, t.bold)
            th = s.size().height
            s.drawAtPoint_((t.x, top + (h - th) / 2))
        for i in self.images:
            images.draw(i.icon, i.x, top + (h - i.icon.size) / 2)
        if pieces is not None:
            NSGraphicsContext.restoreGraphicsState()
            self._outline(shape, top, h)

    @objc.python_method
    def _pieces(self, shape: Shape | None, top: float, h: float) -> Any:
        """The floating bar's pieces as paths; None: it fills the window."""
        if shape is None:
            return None
        out = []
        for x0, x1 in shape.spans:
            if x1 <= x0 or h <= 0:
                continue
            r = min(shape.radius, h / 2, (x1 - x0) / 2)
            out.append(
                NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                    NSMakeRect(x0, top, x1 - x0, h), r, r
                )
            )
        return out

    @objc.python_method
    def _outline(self, shape: Shape | None, top: float, h: float) -> None:
        if shape is None or shape.border is None or shape.border_width <= 0:
            return
        canvas = NativeCanvas()
        for x0, x1 in shape.spans:
            if x1 <= x0 or h <= 0:
                continue
            r = min(shape.radius, h / 2, (x1 - x0) / 2)
            canvas.frame(
                x0, top, x1 - x0, h, shape.border, shape.border_width, r
            )

    @objc.python_method
    def _replay(self, ops: list[Op]) -> None:
        """Draw decorations; one that fails is logged, the bar drawn."""
        if not ops:
            return
        try:
            replay(ops, NativeCanvas())
        except Exception:
            log.exception("drawing the bar's decorations failed")

    @objc.python_method
    def _click(self, event: Any, button: int) -> None:
        point = self.convertPoint_fromView_(event.locationInWindow(), None)
        inset = self.shape.inset if self.shape is not None else 0.0
        h = self.bounds().size.height
        if not inset <= point.y <= h - inset:
            return  # the floating bar's margin: not on a widget
        if self.on_click is not None:
            try:
                self.on_click(point.x, button)
            except Exception:
                log.exception("bar click failed")

    def mouseDown_(self, event: Any) -> None:
        self._click(event, 1)

    def rightMouseDown_(self, event: Any) -> None:
        self._click(event, 3)

    def otherMouseDown_(self, event: Any) -> None:
        self._click(event, 2)


class _BarPanel(NSPanel):
    """A panel macOS lets into the menu bar's strip.

    It moves other windows out of it (the notch's strip too).
    """

    def constrainFrameRect_toScreen_(self, rect: Any, screen: Any) -> Any:
        return rect


class BarWindow:
    """The window a bar is drawn in: borderless, on every Space."""

    def __init__(self, on_click: Callable[[float, int], None]) -> None:
        panel = _BarPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 10, 10),
            NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered,
            False,
        )
        # over the system menu bar (and its icons): with that set to hide,
        # it comes down when the pointer reaches the top, where the bar is
        panel.setLevel_(NSMainMenuWindowLevel + 2)
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(False)
        panel.setReleasedWhenClosed_(False)
        panel.setHidesOnDeactivate_(False)
        panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        view = _BarView.alloc().initWithFrame_(NSMakeRect(0, 0, 10, 10))
        view.on_click = on_click
        panel.setContentView_(view)
        self.panel = panel
        self.view = view
        self._rect: Rect | None = None
        self._drawn: tuple[Any, ...] | None = None
        self._hidden = False

    def set_hidden(self, hidden: bool) -> None:
        """Take the bar off screen, or put it back.

        Off screen, the system menu bar can be reached there.
        """
        if hidden == self._hidden:
            return
        self._hidden = hidden
        if hidden:
            self.panel.orderOut_(None)
        elif self._rect is not None:
            self.panel.orderFrontRegardless()

    def show(self, rect: Rect) -> None:
        """Put the bar at `rect` (Accessibility coordinates)."""
        if rect != self._rect:
            self._rect = rect
            primary_h = NSScreen.screens()[0].frame().size.height
            self.panel.setFrame_display_(
                NSMakeRect(
                    rect.x, primary_h - (rect.y + rect.h), rect.w, rect.h
                ),
                True,
            )
        if not self._hidden:
            self.panel.orderFrontRegardless()

    def draw(
        self,
        background: RGBA,
        fills: Sequence[Fill],
        texts: Sequence[Text],
        shapes: Sequence[Op] = (),
        overlays: Sequence[Op] = (),
        shape: Shape | None = None,
        pictures: Sequence[Image] = (),
    ) -> None:
        """Draw the bar, only if something changed.

        In this order: the background, `shapes`, `fills`, `overlays`, `texts`
        and `pictures`.

        Args:
            background: The bar's colour.
            fills: The widgets' backgrounds.
            texts: The text.
            shapes: Decorations under the fills, recorded on a
                `macintile.canvas.Recording`.
            overlays: Decorations over the fills.
            shape: A floating, rounded or outlined bar's. None: the background
                fills the window.
            pictures: The pictures.
        """
        drawing = (
            background,
            tuple(fills),
            tuple(texts),
            tuple(shapes),
            tuple(overlays),
            shape,
            tuple(pictures),
        )
        if drawing == self._drawn:
            return
        self._drawn = drawing
        self.view.background = background
        self.view.shapes = list(shapes)
        self.view.overlays = list(overlays)
        self.view.shape = shape
        self.view.fills = list(fills)
        self.view.texts = list(texts)
        self.view.images = list(pictures)
        self.view.setNeedsDisplay_(True)

    def close(self) -> None:
        """Close the window for good."""
        self.view.on_click = None
        self.panel.orderOut_(None)
