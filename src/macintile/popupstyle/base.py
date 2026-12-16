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
from macintile.popup import Entry, Item, Slider, Submenu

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
    none), the sliders' values, by entry index, and how far a popup
    taller than its display is scrolled (points)."""

    selected: int | None = None
    values: dict[int, float] = field(default_factory=dict)
    scroll: float = 0.0

    def value(self, entries: Sequence[Entry], index: int) -> float:
        entry = entries[index]
        assert isinstance(entry, Slider)
        return self.values.get(index, entry.value)


def selectable(entry: Entry) -> bool:
    """Whether the selection can rest on an entry: an item with an
    action, a slider or a submenu (not a heading or a separator)."""
    if isinstance(entry, Item):
        return entry.action is not None
    return isinstance(entry, (Slider, Submenu))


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
    style: str,
    option: str,
    value: object,
    low: float = 0,
    whole: bool = False,
) -> None:
    """A number option, at least ``low``; ``whole``: a count (of cells),
    not a fraction."""
    kinds = (int,) if whole else (int, float)
    if not isinstance(value, kinds) or isinstance(value, bool) or value < low:
        what = "a whole number" if whole else "a number"
        raise ValueError(
            f"{style}: {option} must be {what} of at least {low}, "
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
    """What an event asks of the panel: ``redraw`` it; ``close`` the
    popup (and its submenus and the menus it opened from), then ``run``
    an action (after closing, as a menu does); ``open`` the submenu of
    entry ``open`` (after a moment if ``delay``: the pointer only
    passing over it); ``close_child``: close its open submenu; ``back``:
    close this submenu, back to the menu it opened from."""

    redraw: bool = False
    close: bool = False
    run: Callable[[], Any] | None = None
    open: int | None = None
    delay: bool = False
    close_child: bool = False
    back: bool = False


class Controller:
    """A drawn popup's behaviour: which entry is selected, what a click,
    a drag or a key does. Events come in, in the popup's points (y down);
    ``Effect`` s go out."""

    def __init__(
        self,
        entries: Sequence[Entry],
        layout: Layout,
        child: bool = False,
        visible_h: float | None = None,
    ) -> None:
        self.entries = list(entries)
        self.layout = layout
        self.child = child  # a submenu: left and Escape go back
        # whether a submenu of this menu is open (the panel says)
        self.child_open = False
        # the height shown: less than the layout's when it doesn't fit
        # on the display, and then it scrolls
        self.visible_h = (
            layout.h if visible_h is None else min(visible_h, layout.h)
        )
        self.state = State()
        self._dragging: int | None = None

    # Events come in the popup's points as shown (y from its top); the
    # layout's are those plus how far it is scrolled.

    def scroll_by(self, dy: float) -> Effect:
        """Scroll by ``dy`` points (down positive), within the layout. An
        open submenu closes (its line moved)."""
        top = max(0.0, self.layout.h - self.visible_h)
        new = min(top, max(0.0, self.state.scroll + dy))
        if new == self.state.scroll:
            return Effect()
        self.state.scroll = new
        return Effect(redraw=True, close_child=True)

    def _reveal(self, index: int) -> None:
        """Scroll so entry ``index`` shows (all the way to the top or
        bottom for the first or last, so the border shows too)."""
        rows = self.layout.rows
        row = next((r for r in rows if r.index == index), None)
        if row is None:
            return
        top = max(0.0, self.layout.h - self.visible_h)
        if row is rows[0]:
            self.state.scroll = 0.0
        elif row is rows[-1]:
            self.state.scroll = top
        elif row.rect.y < self.state.scroll:
            self.state.scroll = row.rect.y
        elif row.rect.bottom > self.state.scroll + self.visible_h:
            self.state.scroll = row.rect.bottom - self.visible_h
        self.state.scroll = min(top, max(0.0, self.state.scroll))

    def row_at(self, x: float, y: float) -> Row | None:
        for row in self.layout.rows:
            r = row.rect
            if r.x <= x < r.right and r.y <= y < r.bottom:
                return row
        return None

    def hover(self, x: float, y: float) -> Effect:
        row = self.row_at(x, y + self.state.scroll)
        index = row.index if row is not None else None
        selected = self.state.selected
        if (
            index is None
            and selected is not None
            and isinstance(self.entries[selected], Submenu)
        ):
            return Effect()  # off to its submenu, likely: it stays lit
        if index is not None and not selectable(self.entries[index]):
            index = None
        if index == self.state.selected:
            # back from its submenu (← or Escape), then on its line again
            if (
                index is not None
                and isinstance(self.entries[index], Submenu)
                and not self.child_open
            ):
                return Effect(open=index, delay=True)
            return Effect()
        self.state.selected = index
        if index is not None and isinstance(self.entries[index], Submenu):
            return Effect(redraw=True, open=index, delay=True)
        # onto another line: a submenu open from this menu closes
        return Effect(redraw=True, close_child=index is not None)

    def press(self, x: float, y: float) -> Effect:
        row = self.row_at(x, y + self.state.scroll)
        if row is None or not selectable(self.entries[row.index]):
            return Effect()
        self.state.selected = row.index
        entry = self.entries[row.index]
        if isinstance(entry, Slider):
            self._dragging = row.index
            return self._set_from(row, x)
        if isinstance(entry, Submenu):
            return Effect(redraw=True, open=row.index)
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
        """A key: "up", "down", "left", "right", "return", "escape". In a
        submenu, Escape and left (off a slider) go back to its menu."""
        if name == "escape":
            return Effect(back=True) if self.child else Effect(close=True)
        if name in ("up", "down"):
            return self._move(-1 if name == "up" else 1)
        index = self.state.selected
        entry = self.entries[index] if index is not None else None
        if (
            index is not None
            and isinstance(entry, Slider)
            and name in ("left", "right")
        ):
            step = SLIDER_STEP if name == "right" else -SLIDER_STEP
            return self._set(
                index, self.state.value(self.entries, index) + step
            )
        if name == "left" and self.child:
            return Effect(back=True)
        if index is None:
            return Effect()
        if name == "return" and isinstance(entry, Item):
            return self._pick(index)
        if name in ("return", "right") and isinstance(entry, Submenu):
            return Effect(open=index)
        return Effect()

    def select_first(self) -> None:
        """Select the first entry that can be (a submenu opened from the
        keyboard starts there)."""
        self.state.selected = None
        self._move(1)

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
        self._reveal(new)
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


def place_beside(
    size: tuple[float, float],
    parent: Rect,
    row: Rect,
    first_row: float,
    screen: Rect | None,
) -> tuple[float, float]:
    """Where a submenu of ``size`` goes (its top-left, screen coordinates,
    y down): right of its menu ``parent``, its first line (``first_row``
    points from its top) level with the line ``row`` it opened from; left
    of the menu if it doesn't fit on the right; kept on ``screen``."""
    w, h = size
    x, y = parent.right, row.y - first_row
    if screen is not None:
        if x + w > screen.right:
            x = max(screen.x, parent.x - w)
        y = max(screen.y, min(y, screen.bottom - h))
    return x, y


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
