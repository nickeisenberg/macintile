"""A bar's window: a borderless panel across the top of a display that
draws text and boxes and reports clicks.

It sits on every Space, above other windows and the system menu bar
(with that set to hide, it comes down when the pointer reaches the top,
where the bar is; ``set_hidden`` lets it through). It takes clicks but
never focus: clicking it leaves the focused
window focused. What it draws comes laid out already (``barlayout``);
``measure`` gives the text widths that layout needs.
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
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSGraphicsContext,
    NSMainMenuWindowLevel,
    NSMakeRect,
    NSMutableAttributedString,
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
from macintile.geometry import Rect
from macintile.native.canvas import NativeCanvas

log = logging.getLogger(__name__)


class Text(NamedTuple):
    x: float
    text: str
    color: RGBA
    font: str | None
    size: float


class Fill(NamedTuple):
    x: float
    w: float
    color: RGBA
    height: float = 1.0  # of the bar's height, centred


_fonts: dict[tuple[str | None, float], Any] = {}


def _font(name: str | None, size: float) -> Any:
    key = (name, size)
    font = _fonts.get(key)
    if font is None:
        if name is not None:
            font = NSFont.fontWithName_size_(name, size)
            if font is None:
                log.warning("bar: no font named %r; using the system's", name)
        if font is None:
            font = NSFont.systemFontOfSize_(size)
        _fonts[key] = font
    return font


def _string(text: str, rgba: RGBA, font: str | None, size: float) -> Any:
    return NSMutableAttributedString.alloc().initWithString_attributes_(
        text,
        {
            NSFontAttributeName: _font(font, size),
            NSForegroundColorAttributeName: (
                NSColor.colorWithSRGBRed_green_blue_alpha_(*rgba)
            ),
        },
    )


def measure(text: str, font: str | None, size: float) -> float:
    """The width ``text`` takes, drawn in the bar."""
    if not text:
        return 0.0
    return _string(text, (0, 0, 0, 1), font, size).size().width


def _colour(rgba: RGBA) -> Any:
    return NSColor.colorWithSRGBRed_green_blue_alpha_(*rgba)


def _fill(rgba: RGBA, x: float, y: float, w: float, h: float) -> None:
    _colour(rgba).set()
    NSBezierPath.fillRect_(NSMakeRect(x, y, w, h))


class Shape(NamedTuple):
    """A floating, rounded or outlined bar: one piece per span (x from,
    x to), ``inset`` points in from the window's top and bottom, its
    corners rounded by ``radius``, outlined in ``border``."""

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
            _colour(self.background).set()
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
            _fill(f.color, f.x, top + (h - fh) / 2, f.w, fh)
        self._replay(self.overlays)
        for t in self.texts:
            s = _string(t.text, t.color, t.font, t.size)
            th = s.size().height
            s.drawAtPoint_((t.x, top + (h - th) / 2))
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
    """A panel macOS lets into the menu bar's strip: it moves other
    windows out of it (the notch's strip too)."""

    def constrainFrameRect_toScreen_(self, rect: Any, screen: Any) -> Any:
        return rect


class BarWindow:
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
        """Take the bar off screen (the system menu bar can be reached
        there then), or put it back."""
        if hidden == self._hidden:
            return
        self._hidden = hidden
        if hidden:
            self.panel.orderOut_(None)
        elif self._rect is not None:
            self.panel.orderFrontRegardless()

    def show(self, rect: Rect) -> None:
        """Put the bar at ``rect`` (Accessibility coordinates)."""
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
    ) -> None:
        """Draw the bar: ``background``, ``shapes`` (decorations recorded
        on a ``macintile.canvas.Recording``), ``fills``, ``overlays`` (the
        decorations drawn over the fills), then ``texts``; only when that
        changed. ``shape``: a floating, rounded or outlined bar's (None:
        the background fills the window)."""
        drawing = (
            background,
            tuple(fills),
            tuple(texts),
            tuple(shapes),
            tuple(overlays),
            shape,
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
        self.view.setNeedsDisplay_(True)

    def close(self) -> None:
        self.view.on_click = None
        self.panel.orderOut_(None)
