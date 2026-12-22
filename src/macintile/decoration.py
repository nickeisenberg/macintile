"""Decorations.

What is drawn behind a bar widget, given with its `decorations` option.

```python
from macintile.decoration import Pill, Powerline

pill = Pill(color="#2a2a38", group=True)
widget.Clock(decorations=[pill])
widget.Volume(decorations=[Powerline(shape="arrow")])
```

A decoration is a frozen dataclass with two methods to fill in:

- `room(height)`: points it needs beside the widget, (left, right):
  the bar lays the widget out wider by that much (a powerline's arrow);
  (0, 0) for one drawn behind the widget (a pill).
- `draw(canvas, ctx)`: draw it, on a `macintile.canvas.Canvas` in the
  bar's points (y down from the bar's top), with what `ctx` gives:
  the widget's box, the bar's height, the neighbours' colours.

and one it may fill in:

- `area(box)`: where the widget's content goes inside it, an `Area`
  (a rectangle, its corners rounded), or None (the default): anywhere.
  A pill's is inside its edge: the widget's backgrounds (a GroupBox's
  highlight, a `Text`'s `background`) are kept to it, as the bar
  keeps them to its own shape.

With `group=True`, neighbouring widgets that have the same decoration
(the same object) share one: one pill around all of them.

Nothing here imports AppKit: the bar records the drawing
(`Recording`) and replays it in its window.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, NamedTuple

from macintile.canvas import Canvas, Op, Recording
from macintile.color import RGBA
from macintile.geometry import Rect
from macintile.options import (
    check_choice,
    check_colour,
    check_number,
    optional_colour,
)


@dataclass(frozen=True)
class Context:
    """What a decoration draws from: the bar's points, its full height.

    Attributes:
        box: The widget (or the widgets of a group), less the decorations'
            room.
        outer: The same, with it.
        height: The bar's height.
        background: The widget's own background colour (the first of a
            group's).
        before: The left neighbour's background. None: none, the bar's shows.
        after: The right neighbour's background. None: none, the bar's shows.
        bar_background: The bar's background.
    """

    box: Rect
    outer: Rect
    height: float
    background: RGBA | None
    before: RGBA | None
    after: RGBA | None
    bar_background: RGBA


class Area(NamedTuple):
    """Where a widget's content goes inside a decoration.

    Attributes:
        rect: The rectangle.
        radius: How round its corners are.
    """

    rect: Rect
    radius: float = 0.0


@dataclass(frozen=True)
class Decoration:
    """The base of every decoration; see the module's docstring.

    A subclass sets `over = True` to draw over the widget's background (a
    line, an outline), not under it.

    Args:
        group: Neighbouring widgets that have this same decoration (the same
            object) share one: one pill around all of them.
    """

    group: bool = False
    over: ClassVar[bool] = False

    @property
    def name(self) -> str:
        return type(self).__name__

    def room(self, height: float) -> tuple[float, float]:
        """Points it needs left and right of the widget."""
        return 0.0, 0.0

    def draw(self, canvas: Canvas, ctx: Context) -> None:
        raise NotImplementedError

    def area(self, box: Rect) -> Area | None:
        """Where the content of a widget (or group) in `box` goes inside it.

        None: anywhere.
        """
        return None

    def replace(self, **changes: Any) -> Any:
        """A copy with `changes` (checked like the original)."""
        return dataclasses.replace(self, **changes)


def _inset(box: Rect, x: float, y: float) -> Rect:
    return Rect(box.x + x, box.y + y, box.w - 2 * x, box.h - 2 * y)


def _inside(r: Rect, radius: float, edge: float) -> Area:
    """The area inside a rounded rectangle's edge.

    Args:
        r: The rectangle.
        radius: Its corners' radius.
        edge: A border's width. Nothing is left if it is too wide.
    """
    inner = _inset(r, edge, edge)
    if inner.w <= 0 or inner.h <= 0:
        return Area(Rect(r.x, r.y, 0, 0))
    return Area(inner, max(0.0, radius - edge))


@dataclass(frozen=True)
class Pill(Decoration):
    """A rounded box behind the widget.

    With a transparent bar (`background="#00000000"`), pills float.

    Example:
        `widget.Clock(decorations=[Pill(color="#2a2a38")])`

    Args:
        color: Its colour.
        radius: How round its corners are; at most half its height, for round
            ends.
        margin_x: Points between it and the widget's ends.
        margin_y: Points between it and the bar's top and bottom.
        border: The colour of its outline. None: none.
        border_width: Its outline's width in points.
        group: Neighbouring widgets that have this same decoration (the same
            object) share one: one pill around all of them.
    """

    color: str = "#2a2a38"
    radius: float = 8
    margin_x: float = 2
    margin_y: float = 3
    border: str | None = None
    border_width: float = 0

    def __post_init__(self) -> None:
        check_colour(self.name, "color", self.color)
        optional_colour(self.name, "border", self.border)
        for option in ("radius", "margin_x", "margin_y", "border_width"):
            check_number(self.name, option, getattr(self, option))

    def draw(self, canvas: Canvas, ctx: Context) -> None:
        r = _inset(ctx.box, self.margin_x, self.margin_y)
        if r.w <= 0 or r.h <= 0:
            return
        radius = min(self.radius, r.h / 2, r.w / 2)
        colour = check_colour(self.name, "color", self.color)
        canvas.rect(r.x, r.y, r.w, r.h, colour, radius)
        border = optional_colour(self.name, "border", self.border)
        if border is not None and self.border_width > 0:
            canvas.frame(r.x, r.y, r.w, r.h, border, self.border_width, radius)

    def area(self, box: Rect) -> Area | None:
        r = _inset(box, self.margin_x, self.margin_y)
        radius = min(self.radius, max(0.0, r.h / 2), max(0.0, r.w / 2))
        edge = self.border_width if self.border is not None else 0.0
        return _inside(r, radius, edge)


@dataclass(frozen=True)
class Border(Decoration):
    """An outline around the widget.

    Args:
        color: Its colour.
        width: Its width in points.
        radius: How round its corners are.
        margin_x: Points between it and the widget's ends.
        margin_y: Points between it and the bar's top and bottom.
        group: Neighbouring widgets that have this same decoration (the same
            object) share one: one pill around all of them.
    """

    color: str = "#7e98e8"
    width: float = 1
    radius: float = 0
    margin_x: float = 2
    margin_y: float = 3
    over: ClassVar[bool] = True

    def __post_init__(self) -> None:
        check_colour(self.name, "color", self.color)
        for option in ("width", "radius", "margin_x", "margin_y"):
            check_number(self.name, option, getattr(self, option))

    def draw(self, canvas: Canvas, ctx: Context) -> None:
        r = _inset(ctx.box, self.margin_x, self.margin_y)
        if r.w <= 0 or r.h <= 0 or self.width <= 0:
            return
        colour = check_colour(self.name, "color", self.color)
        radius = min(self.radius, r.h / 2, r.w / 2)
        canvas.frame(r.x, r.y, r.w, r.h, colour, self.width, radius)

    def area(self, box: Rect) -> Area | None:
        r = _inset(box, self.margin_x, self.margin_y)
        radius = min(self.radius, max(0.0, r.h / 2), max(0.0, r.w / 2))
        return _inside(r, radius, self.width)


SIDES = ("bottom", "top")


@dataclass(frozen=True)
class Underline(Decoration):
    """A line under the widget, or over it.

    Args:
        color: Its colour.
        width: Its thickness in points.
        margin_x: Points in from the widget's ends.
        position: "bottom" (under the widget) or "top" (over it).
        group: Neighbouring widgets that have this same decoration (the same
            object) share one: one pill around all of them.
    """

    color: str = "#7e98e8"
    width: float = 2
    margin_x: float = 0
    position: str = "bottom"
    over: ClassVar[bool] = True

    def __post_init__(self) -> None:
        check_colour(self.name, "color", self.color)
        check_number(self.name, "width", self.width)
        check_number(self.name, "margin_x", self.margin_x)
        check_choice(self.name, "position", self.position, SIDES)

    def draw(self, canvas: Canvas, ctx: Context) -> None:
        b = ctx.box
        x0, x1 = b.x + self.margin_x, b.right - self.margin_x
        if x1 <= x0 or self.width <= 0:
            return
        half = self.width / 2
        y = b.y + half if self.position == "top" else b.bottom - half
        colour = check_colour(self.name, "color", self.color)
        canvas.line(x0, y, x1, y, colour, self.width)


SHAPES = ("arrow", "slant", "round")
ENDS = ("right", "left")


@dataclass(frozen=True)
class Powerline(Decoration):
    """A powerline separator at one side of the widget.

    Give the widgets backgrounds for it to join them: it is drawn over the
    neighbour's background.

    Args:
        shape: "arrow", "slant" or "round".
        side: "right" or "left".
        size: Points wide. None: half the bar's height, rounded up.
        color: Its colour. None: the widget's background.
        group: Neighbouring widgets that have this same decoration (the same
            object) share one: one pill around all of them.
    """

    shape: str = "arrow"
    side: str = "right"
    size: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        check_choice(self.name, "shape", self.shape, SHAPES)
        check_choice(self.name, "side", self.side, ENDS)
        if self.size is not None:
            check_number(self.name, "size", self.size)
        optional_colour(self.name, "color", self.color)

    def _size(self, height: float) -> float:
        if self.size is None:
            return float(math.ceil(height / 2))  # whole: no seam at its end
        return float(self.size)

    def room(self, height: float) -> tuple[float, float]:
        size = self._size(height)
        return (size, 0.0) if self.side == "left" else (0.0, size)

    def draw(self, canvas: Canvas, ctx: Context) -> None:
        colour = optional_colour(self.name, "color", self.color)
        colour = colour or ctx.background
        if colour is None:
            return
        size = self._size(ctx.height)
        b = ctx.box
        if self.side == "right":
            edge, neighbour, sign = b.right, ctx.after, 1.0
            region = Rect(b.right, b.y, size, b.h)
        else:
            edge, neighbour, sign = b.x, ctx.before, -1.0
            region = Rect(b.x - size, b.y, size, b.h)
        if neighbour is not None:
            canvas.rect(region.x, region.y, region.w, region.h, neighbour)
        points = shape_points(self.shape, edge, b.y, size, b.h, sign)
        canvas.polygon(points, colour)


def shape_points(
    shape: str, edge: float, top: float, size: float, h: float, sign: float
) -> list[tuple[float, float]]:
    """A powerline shape's outline.

    Args:
        shape: "arrow", "slant" or "round".
        edge: The x it starts from.
        top: Its top.
        size: Points out from `edge`.
        h: Its height.
        sign: 1 points right, -1 left.
    """
    tip = edge + sign * size
    bottom = top + h
    if shape == "arrow":
        return [(edge, top), (tip, top + h / 2), (edge, bottom)]
    if shape == "slant":
        return [(edge, top), (tip, top), (edge, bottom)]
    steps = 12  # round: half an ellipse
    return [
        (
            edge + sign * size * math.sin(math.pi * i / steps),
            top + h / 2 - (h / 2) * math.cos(math.pi * i / steps),
        )
        for i in range(steps + 1)
    ]


# -- drawing a bar's decorations ---------------------------------------------


@dataclass(frozen=True)
class Slot:
    """A laid-out widget, for `draw_all`.

    Attributes:
        x: Its left edge, with the decorations' room.
        w: Its width, with the decorations' room.
        left: The widget's own left edge.
        right: The widget's own right edge.
        decorations: Its decorations.
        background: Its background colour.
    """

    x: float
    w: float
    left: float
    right: float
    decorations: tuple[Decoration, ...]
    background: RGBA | None


def _touching(a: Slot, b: Slot) -> bool:
    return abs(a.x + a.w - b.x) < 0.5


def _extent(
    slots: Sequence[Slot], i: int, deco: Decoration
) -> tuple[int, int]:
    """The run of touching widgets a decoration is drawn once over.

    Args:
        slots: The widgets, left to right.
        i: The widget's index.
        deco: Its decoration.

    Returns:
        The first and last of the slots that share it; just `i` for one not
        grouped.
    """
    first = last = i
    if deco.group:
        while (
            first > 0
            and _touching(slots[first - 1], slots[first])
            and _has(slots[first - 1], deco)
        ):
            first -= 1
        while (
            last + 1 < len(slots)
            and _touching(slots[last], slots[last + 1])
            and _has(slots[last + 1], deco)
        ):
            last += 1
    return first, last


def _boxes(
    slots: Sequence[Slot], first: int, last: int, top: float, height: float
) -> tuple[Rect, Rect]:
    """The outer box of slots `first`..`last`, and the box inside it.

    Inside the decorations' room.
    """
    a, b = slots[first], slots[last]
    outer = Rect(a.x, top, b.x + b.w - a.x, height)
    box = Rect(outer.x + a.left, top, outer.w - a.left - b.right, height)
    return outer, box


def draw_all(
    slots: Sequence[Slot],
    height: float,
    bar_background: RGBA,
    top: float = 0.0,
) -> tuple[list[Op], list[Op]]:
    """Draw the decorations of a bar's shown widgets.

    The drawing is recorded. A grouped decoration is drawn once over the run of
    touching widgets that share it.

    Args:
        slots: The widgets, left to right.
        height: The height of the band the bar is drawn in.
        bar_background: The bar's background.
        top: The top of that band in the bar's window (a floating bar's,
            inside its margin).

    Returns:
        What goes under the widgets' backgrounds, and what goes over them.
    """
    under, over = Recording(), Recording()
    for i, slot in enumerate(slots):
        for deco in slot.decorations:
            first, j = _extent(slots, i, deco)
            if first != i:
                continue  # drawn with the group's first
            rec = over if deco.over else under
            outer, box = _boxes(slots, i, j, top, height)
            before = (
                slots[i - 1].background
                if i > 0 and _touching(slots[i - 1], slot)
                else None
            )
            after = (
                slots[j + 1].background
                if j + 1 < len(slots) and _touching(slots[j], slots[j + 1])
                else None
            )
            ctx = Context(
                box,
                outer,
                height,
                slot.background,
                before,
                after,
                bar_background,
            )
            if box.w > 0:
                deco.draw(rec, ctx)
    return under.ops, over.ops


def clips(
    slots: Sequence[Slot], height: float, top: float = 0.0
) -> list[tuple[Area, ...]]:
    """For each slot, the areas its widget's backgrounds are kept to.

    One per decoration with an `area` (a grouped one's over its whole group),
    all of which they must be inside; () for none.
    """
    out = []
    for i, slot in enumerate(slots):
        areas = []
        for deco in slot.decorations:
            first, last = _extent(slots, i, deco)
            _, box = _boxes(slots, first, last, top, height)
            area = deco.area(box)
            if area is not None:
                areas.append(area)
        out.append(tuple(areas))
    return out


def _has(slot: Slot, deco: Decoration) -> bool:
    return any(d is deco for d in slot.decorations)
