"""How a widget's popup menu looks: the style abstraction.

A widget builds its menu as a list of entries (``macintile.popup``) and
``wm.show_popup`` hands it to the widget's style (its ``popup`` option):

- ``PopupStyle``: what every style is.
- ``NativeStyle``: the standard macOS menu (the default). macOS draws and
  runs it.
- ``DrawnStyle``: macintile's own panel. macintile owns the window, places
  it under the widget, closes it (a click outside, Escape, a second click
  on the widget), and handles the arrow keys, Return, hover and slider
  dragging (``Controller``). A drawn style only sizes the menu
  (``layout``) and draws it (``draw``) on a ``Canvas``: it never handles
  events.

Nothing here imports AppKit: ``wm.show_popup`` hands a native style's
menu to ``macintile.native.popup`` and a drawn one to
``macintile.native.popuppanel``. So styles are checked as the config
loads and can be tested alone.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from macintile import color
from macintile.color import RGBA
from macintile.geometry import Rect
from macintile.popup import Entry, Item, Slider

Measure = Callable[[str, "str | None", float], tuple[float, float]]
"""The size (width, line height) of a text in a font (None: the
system's) and size."""


class Canvas(Protocol):
    """What a drawn style draws on: points, the origin at the popup's
    top-left, y down."""

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: RGBA,
        font: str | None,
        size: float,
    ) -> None:
        """``s`` with its line's top-left at (x, y)."""
        ...

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        radius: float = 0,
    ) -> None:
        """A filled rectangle, its corners rounded by ``radius``."""
        ...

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
        """A rectangle's outline, ``width`` thick, inside the rectangle."""
        ...

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: RGBA,
        width: float = 1,
    ) -> None:
        """A straight line."""
        ...

    def measure(
        self, s: str, font: str | None, size: float
    ) -> tuple[float, float]:
        """Like ``Measure``."""
        ...


@dataclass(frozen=True)
class Row:
    """Where an entry is drawn (``index`` in the entries), in points from
    the popup's top-left; ``track`` is a slider's track, where a click or
    drag sets its value."""

    index: int
    rect: Rect
    track: Rect | None = None


@dataclass(frozen=True)
class Layout:
    """The popup's size and where each entry is. ``data`` is the style's
    own, for ``draw`` (a grid style keeps its cell size there)."""

    w: float
    h: float
    rows: tuple[Row, ...]
    data: Any = None


@dataclass
class State:
    """What changes while the popup is open: the selected entry (None:
    none) and the sliders' values, by entry index."""

    selected: int | None = None
    values: dict[int, float] = field(default_factory=dict)

    def value(self, entries: Sequence[Entry], index: int) -> float:
        entry = entries[index]
        assert isinstance(entry, Slider)
        return self.values.get(index, entry.value)


def selectable(entry: Entry) -> bool:
    """Whether the selection can rest on an entry: an item with an
    action, or a slider (not a heading or a separator)."""
    if isinstance(entry, Item):
        return entry.action is not None
    return isinstance(entry, Slider)


def check_colour(style: str, option: str, value: object) -> RGBA:
    """A style's colour option, checked as the config loads."""
    if not isinstance(value, str):
        raise ValueError(
            f'{style}: {option} must be a colour like "#ff8800", not {value!r}'
        )
    try:
        return color.parse(value)
    except ValueError as e:
        raise ValueError(f"{style}: {option}: {e}") from None


def check_choice(style: str, option: str, value: object, choices: Any) -> None:
    if value not in choices:
        raise ValueError(
            f"{style}: {option} must be one of "
            + ", ".join(repr(c) for c in choices)
            + f", not {value!r}"
        )


def check_number(
    style: str, option: str, value: object, low: float = 0
) -> None:
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or value < low
    ):
        raise ValueError(
            f"{style}: {option} must be a number of at least {low}, "
            f"not {value!r}"
        )


def check_font(style: str, font: object, fontsize: object) -> None:
    if font is not None and not isinstance(font, str):
        raise ValueError(f"{style}: font must be a name or None: {font!r}")
    check_number(style, "fontsize", fontsize, 1)


@dataclass(frozen=True)
class PopupStyle:
    """What every popup style is. Styles are frozen dataclasses:
    ``style.replace(foreground=...)`` makes a changed copy."""

    def replace(self, **changes: Any) -> Any:
        """A copy with ``changes`` (checked like the original)."""
        return dataclasses.replace(self, **changes)


@dataclass(frozen=True)
class NativeStyle(PopupStyle):
    """The standard macOS menu: macOS decides how it looks."""


@dataclass(frozen=True)
class DrawnStyle(PopupStyle):
    """A popup macintile draws itself. A subclass fills in ``layout`` and
    ``draw``; macintile does the rest."""

    def layout(self, entries: Sequence[Entry], measure: Measure) -> Layout:
        """The popup's size and each entry's ``Row``. Entries without a
        row can't be clicked."""
        raise NotImplementedError

    def draw(
        self,
        canvas: Canvas,
        entries: Sequence[Entry],
        layout: Layout,
        state: State,
    ) -> None:
        """Draw the whole popup (background, border, every entry)."""
        raise NotImplementedError


# -- behaviour, the same for every drawn style -------------------------------

SLIDER_STEP = 0.05  # a slider's change per arrow key


@dataclass(frozen=True)
class Effect:
    """What an event asks of the panel: ``redraw`` it, ``close`` it,
    then ``run`` an action (after closing, as a menu does)."""

    redraw: bool = False
    close: bool = False
    run: Callable[[], Any] | None = None


class Controller:
    """A drawn popup's behaviour: which entry is selected, what a click,
    a drag or a key does. Events come in, in the popup's points (y down);
    ``Effect`` s go out."""

    def __init__(self, entries: Sequence[Entry], layout: Layout) -> None:
        self.entries = list(entries)
        self.layout = layout
        self.state = State()
        self._dragging: int | None = None

    def row_at(self, x: float, y: float) -> Row | None:
        for row in self.layout.rows:
            r = row.rect
            if r.x <= x < r.right and r.y <= y < r.bottom:
                return row
        return None

    def hover(self, x: float, y: float) -> Effect:
        row = self.row_at(x, y)
        index = row.index if row is not None else None
        if index is not None and not selectable(self.entries[index]):
            index = None
        if index == self.state.selected:
            return Effect()
        self.state.selected = index
        return Effect(redraw=True)

    def press(self, x: float, y: float) -> Effect:
        row = self.row_at(x, y)
        if row is None or not selectable(self.entries[row.index]):
            return Effect()
        self.state.selected = row.index
        entry = self.entries[row.index]
        if isinstance(entry, Slider):
            self._dragging = row.index
            return self._set_from(row, x)
        return self._pick(row.index)

    def drag(self, x: float, y: float) -> Effect:
        if self._dragging is None:
            return Effect()
        row = next(r for r in self.layout.rows if r.index == self._dragging)
        return self._set_from(row, x)

    def release(self) -> Effect:
        self._dragging = None
        return Effect()

    def key(self, name: str) -> Effect:
        """A key: "up", "down", "left", "right", "return", "escape"."""
        if name == "escape":
            return Effect(close=True)
        if name in ("up", "down"):
            return self._move(-1 if name == "up" else 1)
        index = self.state.selected
        if index is None:
            return Effect()
        entry = self.entries[index]
        if isinstance(entry, Slider) and name in ("left", "right"):
            step = SLIDER_STEP if name == "right" else -SLIDER_STEP
            return self._set(
                index, self.state.value(self.entries, index) + step
            )
        if name == "return" and isinstance(entry, Item):
            return self._pick(index)
        return Effect()

    def _move(self, step: int) -> Effect:
        order = [i for i, e in enumerate(self.entries) if selectable(e)]
        if not order:
            return Effect()
        if self.state.selected not in order:
            new = order[0] if step > 0 else order[-1]
        else:
            at = order.index(self.state.selected)
            new = order[(at + step) % len(order)]
        self.state.selected = new
        return Effect(redraw=True)

    def _pick(self, index: int) -> Effect:
        entry = self.entries[index]
        assert isinstance(entry, Item)
        return Effect(close=True, run=entry.action)

    def _set_from(self, row: Row, x: float) -> Effect:
        track = row.track or row.rect
        value = (x - track.x) / track.w if track.w > 0 else 0.0
        return self._set(row.index, value)

    def _set(self, index: int, value: float) -> Effect:
        value = min(1.0, max(0.0, value))
        entry = self.entries[index]
        assert isinstance(entry, Slider)
        if value == self.state.value(self.entries, index):
            return Effect()
        self.state.values[index] = value
        on_change = entry.on_change
        return Effect(redraw=True, run=lambda: on_change(value))


def place(
    size: tuple[float, float],
    anchor: Rect | None,
    pointer: tuple[float, float],
    screen: Rect | None,
) -> tuple[float, float]:
    """Where a popup of ``size`` goes (its top-left, screen coordinates,
    y down): under the widget's bottom-left, else at the pointer, kept on
    ``screen`` (the display's usable area)."""
    w, h = size
    x, y = (anchor.x, anchor.bottom) if anchor is not None else pointer
    if screen is not None:
        x = max(screen.x, min(x, screen.right - w))
        y = max(screen.y, min(y, screen.bottom - h))
    return x, y


def has_checks(entries: Sequence[Entry]) -> bool:
    """Whether any item is checked (a style may keep room for the mark
    only then)."""
    return any(isinstance(e, Item) and e.checked for e in entries)
