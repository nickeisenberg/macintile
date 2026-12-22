"""Where the bar goes on a display, and where its widgets go in it.

Plain geometry, without AppKit, so it can be tested: text is measured by a
`measure` function the caller passes in (AppKit's, in the real bar).
Coordinates are Accessibility ones (origin top-left, y down), as in
`geometry`; x inside the bar counts from its left edge.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Sequence
from typing import Any, NamedTuple

from macintile.geometry import Rect
from macintile.widget.base import Piece, Widget
from macintile.widget.spacer import Spacer

log = logging.getLogger(__name__)

ELLIPSIS = "…"


class Notch(NamedTuple):
    """A display's camera notch.

    Attributes:
        left: The width of the room left of it.
        right: The x (from the display's left edge) where the room right of it
            starts.
        height: The strip's height.
    """

    left: float
    right: float
    height: float


class BarGeometry(NamedTuple):
    """Where a bar is, and the spans its widgets may use.

    A floating bar draws one piece per span.

    Attributes:
        rect: Its window, with its margin.
        spans: Two, either side of a notch, or one: (x from, x to).
        inset: Points in from the window's top and bottom that a floating
            bar is drawn.
    """

    rect: Rect
    spans: tuple[tuple[float, float], ...]
    inset: float = 0.0

    @property
    def height(self) -> float:
        """The drawn bar's height, without its margin."""
        return self.rect.h - 2 * self.inset


def bar_geometry(
    frame: Rect,
    usable: Rect,
    size: float,
    menu_bar_hidden: bool,
    notch: Notch | None,
    menu_bar_height: float = 0,
    margin: float = 0,
    position: str = "top",
) -> BarGeometry:
    """Where a `size` tall bar goes on a display.

    At the bottom, it sits on the usable area's bottom edge (above the
    Dock), as wide as the usable area; the menu bar and the notch don't
    matter there.

    The menu bar hidden, the bar takes the top of the display; beside a
    notch it fills the strip there, at the strip's height, split around
    the notch. Then it is at least `menu_bar_height` tall, so the menu
    bar, coming down under it, doesn't show below it. The menu bar
    showing, the bar goes just below it.

    A margin keeps the bar that far from the display's edges and the
    notch: its window grows by it above and below, the bar `size` tall
    in the middle (beside a notch, the strip's height stays, and the bar
    is thinner). The window's margin is see-through: a menu bar set to
    hide shows there when it comes down. A margin too big for the room
    is cut down to fit.

    Args:
        frame: The whole display.
        usable: Its usable area: no menu bar, no Dock.
        size: The bar's height.
        menu_bar_hidden: Whether the menu bar hides itself.
        notch: The display's notch, or None.
        menu_bar_height: The menu bar's height.
        margin: Points between the bar and the display's edges.
        position: "top" or "bottom".
    """
    if position == "bottom":
        m = _fit_margin(margin, usable.w, None)
        h = size + 2 * m
        rect = Rect(usable.x, usable.bottom - h, usable.w, h)
        return BarGeometry(rect, ((m, usable.w - m),), m)
    if notch is not None and not 0 < notch.left < notch.right < frame.w:
        notch = None
    m = _fit_margin(margin, frame.w, notch)
    whole = ((m, frame.w - m),)
    if not menu_bar_hidden:
        rect = Rect(frame.x, usable.y, frame.w, size + 2 * m)
        return BarGeometry(rect, whole, m)
    if notch is not None:
        h = max(notch.height, menu_bar_height)
        inset = min(m, max(0.0, (h - 1) / 2))
        return BarGeometry(
            Rect(frame.x, frame.y, frame.w, h),
            ((m, notch.left - m), (notch.right + m, frame.w - m)),
            inset,
        )
    h = max(size + 2 * m, menu_bar_height)
    inset = (h - size) / 2 if m > 0 else 0.0  # a floating bar: size tall
    return BarGeometry(Rect(frame.x, frame.y, frame.w, h), whole, inset)


def _fit_margin(margin: float, width: float, notch: Notch | None) -> float:
    """`margin`, cut down so each piece of the bar keeps some room."""
    room = width / 2 if notch is None else min(notch.left, width - notch.right)
    fit = max(0.0, room / 4)
    if margin > fit:
        log.warning(
            "bar: margin %s is too big for the display; using %s", margin, fit
        )
        return fit
    return margin


def reserve(usable: Rect, bar: Rect, position: str = "top") -> Rect:
    """`usable` less the room a bar takes.

    Args:
        usable: The usable area.
        bar: The bar's window.
        position: "top" or "bottom": which end of `usable` it takes.
    """
    if position == "bottom":
        bottom = min(usable.bottom, bar.y)
        if bottom >= usable.bottom:
            return usable
        return Rect(usable.x, usable.y, usable.w, max(1, bottom - usable.y))
    top = max(usable.y, bar.bottom)
    if top <= usable.y:
        return usable
    return Rect(usable.x, top, usable.w, max(1, usable.bottom - top))


# -- the widgets in the bar ---------------------------------------------------


class Block(NamedTuple):
    """A widget, ready to be laid out: its pieces, already drawn."""

    slot: int  # the widget's place in the bar's widget list
    widget: Widget
    pieces: list[Piece]


class Placed(NamedTuple):
    """A piece of text placed in the bar.

    Attributes:
        slot: Its widget's index.
        x: Its left edge, with its `pad`.
        w: Its width, with its `pad`.
        text: The text, cut short if it had to be.
        piece: The piece it is.
    """

    slot: int
    x: float
    w: float
    text: str
    piece: Piece


class Box(NamedTuple):
    """A widget's place in the bar.

    Attributes:
        slot: Its widget's index.
        x: Its left edge, with its decorations' room.
        w: Its width, with its decorations' room.
        left: The widget's own left edge.
        right: The widget's own right edge.
    """

    slot: int
    x: float
    w: float
    left: float = 0.0
    right: float = 0.0


class Layout(NamedTuple):
    boxes: list[Box]
    placed: list[Placed]


# measure(text, widget) its width in the widget's font; with a third
# argument True, in the bold version of it
Measure = Callable[..., float]


def _width(text: str, w: Widget, p: Piece, measure: Measure) -> float:
    """`text` measured as piece `p` of `w` draws it."""
    return measure(text, w, True) if p.bold else measure(text, w)


def truncate(text: str, width: float, measure: Callable[[str], float]) -> str:
    """`text`, cut short with "…" to fit `width`; "" if not even that fits."""
    if measure(text) <= width:
        return text
    lo, hi = 0, len(text)  # the longest prefix that fits, with the "…"
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(text[:mid] + ELLIPSIS) <= width:
            lo = mid
        else:
            hi = mid - 1
    if lo == 0:
        return ELLIPSIS if measure(ELLIPSIS) <= width else ""
    return text[:lo].rstrip() + ELLIPSIS


def _piece_width(p: Piece, w: Widget, measure: Measure) -> float:
    if p.image is not None:
        return p.image.size + 2 * p.pad
    return _width(p.text, w, p, measure) + 2 * p.pad


def room(
    w: Widget,
    height: float,
    before: Widget | None = None,
    after: Widget | None = None,
) -> tuple[float, float]:
    """The room a widget's decorations take left and right of it.

    A grouped decoration takes it only at its group's ends: not on a side where
    the neighbour (`before`, `after`) has the same one. One that fails (logged)
    takes none, so it does not take the bar down.
    """
    left = right = 0.0
    for d in w.decorations:
        try:
            dl, dr = map(float, d.room(height))
        except Exception:
            log.exception("%r: room failed", d)
            continue
        if d.group and before is not None and _shares(before, d):
            dl = 0.0
        if d.group and after is not None and _shares(after, d):
            dr = 0.0
        left, right = left + dl, right + dr
    return left, right


def _shares(w: Widget, deco: Any) -> bool:
    return any(d is deco for d in w.decorations)


def _rooms(
    blocks: Sequence[Block], height: float
) -> dict[int, tuple[float, float]]:
    """Each shown widget's decorations' room (by slot).

    Widgets with nothing to show have none, and don't count as neighbours.
    """
    shown = [b for b in blocks if b.pieces]
    out: dict[int, tuple[float, float]] = {}
    for i, b in enumerate(shown):
        before = shown[i - 1].widget if i > 0 else None
        after = shown[i + 1].widget if i + 1 < len(shown) else None
        out[b.slot] = room(b.widget, height, before, after)
    return out


def _natural(b: Block, measure: Measure) -> float:
    """A widget's own width.

    Its pieces and its padding; a fixed Spacer's length. In whole points: a
    background and the decoration that meets it (a powerline's arrow) are
    drawn apart, and in the middle of a pixel a seam shows between them.
    """
    if isinstance(b.widget, Spacer) and b.widget.length is not None:
        return float(math.ceil(b.widget.length))
    if not b.pieces:
        return 0.0
    content = sum(_piece_width(p, b.widget, measure) for p in b.pieces)
    return float(math.ceil(content + 2 * b.widget.padding))


def _is_notch_spacer(b: Block) -> bool:
    return isinstance(b.widget, Spacer) and b.widget.stretch


def split_for_notch(
    blocks: Sequence[Block], n_spans: int
) -> list[list[Block]]:
    """The widgets for each span.

    With two (a notch), those before the first stretching Spacer go left, those
    after it right.
    """
    if n_spans < 2:
        return [list(blocks)]
    for i, b in enumerate(blocks):
        if _is_notch_spacer(b):
            return [list(blocks[:i]), list(blocks[i + 1 :])]
    return [list(blocks), []]


def _place_span(
    blocks: list[Block],
    start: float,
    end: float,
    measure: Measure,
    align_right: bool,
    out: Layout,
    height: float,
) -> None:
    start, end = math.ceil(start), math.floor(end)  # whole points: _natural
    avail = end - start
    rooms = _rooms(blocks, height)
    widths = {
        b.slot: _natural(b, measure) + sum(rooms.get(b.slot, (0.0, 0.0)))
        for b in blocks
    }
    stretchy = [b for b in blocks if b.widget.stretch]
    fixed = sum(widths[b.slot] for b in blocks if not b.widget.stretch)
    free = avail - fixed
    if stretchy:
        share = max(0, math.floor(free / len(stretchy)))
        for b in stretchy:
            widths[b.slot] = share
        # the last takes what is left over
        widths[stretchy[-1].slot] += max(0.0, free - share * len(stretchy))
        free = 0.0
    x = start + (max(0.0, free) if align_right else 0.0)
    for b in blocks:
        w = widths[b.slot]
        if x + w > end + 0.5:  # no room left: drop the rest
            if b.widget.stretch or x >= end:
                break
            w = end - x  # cut the last widget short
        left, right = rooms.get(b.slot, (0.0, 0.0))
        left = min(left, w)  # a widget cut short: its room too
        right = min(right, w - left)
        out.boxes.append(Box(b.slot, x, w, left, right))
        _place_pieces(b, x + left, w - left - right, measure, out)
        x += w


def _place_pieces(
    b: Block, x: float, w: float, measure: Measure, out: Layout
) -> None:
    pad = b.widget.padding
    px = x + pad
    end = x + w - pad
    for p in b.pieces:
        pw = _piece_width(p, b.widget, measure)
        if px + pw > end + 0.5:
            if p.image is not None:  # a picture is never cut short
                break
            space = end - px - 2 * p.pad
            text = truncate(
                p.text, space, lambda t, p=p: _width(t, b.widget, p, measure)
            )
            if text:
                tw = _width(text, b.widget, p, measure) + 2 * p.pad
                out.placed.append(Placed(b.slot, px, tw, text, p))
            break
        out.placed.append(Placed(b.slot, px, pw, p.text, p))
        px += pw


def layout(
    blocks: Sequence[Block],
    spans: Sequence[tuple[float, float]],
    measure: Measure,
    height: float = 0.0,
) -> Layout:
    """Place the widgets in the bar's spans, left to right.

    Stretching widgets (WindowName, Spacer) share the free room. With no
    stretching widget, the span right of a notch puts its widgets at its right
    end. What doesn't fit is cut short ("…") or left out.

    Args:
        blocks: The widgets' pieces.
        spans: Where widgets may go: (x from, x to).
        measure: Measures a piece's text.
        height: The bar's, which decorations' room may depend on.
    """
    out = Layout([], [])
    groups = split_for_notch(blocks, len(spans))
    for i, (span, group) in enumerate(zip(spans, groups, strict=False)):
        _place_span(group, span[0], span[1], measure, i > 0, out, height)
    return out


def hit(lay: Layout, x: float) -> tuple[int, Any] | None:
    """The widget (its slot) and the key of the piece at `x`.

    None if no widget is there.
    """
    for box in lay.boxes:
        if box.x <= x < box.x + box.w:
            for p in lay.placed:
                if p.slot == box.slot and p.x <= x < p.x + p.w:
                    return box.slot, p.piece.key
            return box.slot, None
    return None
