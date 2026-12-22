"""How a widget's popup menu looks: the style abstraction.

A widget builds its menu as a list of entries (`macintile.popup`) and
`wm.show_popup` hands it to the widget's style (its `popup` option):

- `PopupStyle`: what every style is.
- `NativeStyle`: the standard macOS menu (the default). macOS draws and
  runs it.
- `DrawnStyle`: macintile's own panel. macintile owns the window, places
  it under the widget, closes it (a click outside, Escape, a second click
  on the widget), and handles the arrow keys, Return, hover and slider
  dragging (`Controller`). A drawn style only sizes the menu
  (`layout`) and draws it (`draw`) on a `Canvas`: it never handles
  events.

Nothing here imports AppKit: `wm.show_popup` hands a native style's
menu to `macintile.native.popup` and a drawn one to
`macintile.native.popuppanel`. So styles are checked as the config
loads and can be tested alone.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from macintile.canvas import Canvas
from macintile.geometry import Rect
from macintile.popup import Entry, Item, Slider, Submenu

__all__ = ["Canvas"]  # popup styles draw on it

Measure = Callable[[str, "str | None", float], tuple[float, float]]
"""The size (width, line height) of a text in a font (None: the
system's) and size."""


@dataclass(frozen=True)
class Row:
    """Where an entry is drawn, in points from the popup's top-left.

    Attributes:
        index: Its index in the entries.
        rect: Its line.
        track: A slider's track, where a click or drag sets its value.
    """

    index: int
    rect: Rect
    track: Rect | None = None


@dataclass(frozen=True)
class Layout:
    """The popup's size and where each entry is.

    Attributes:
        w: Its width.
        h: Its height.
        rows: Where each entry is.
        data: The style's own, for `draw` (a grid style keeps its cell size
            there).
    """

    w: float
    h: float
    rows: tuple[Row, ...]
    data: Any = None


@dataclass
class State:
    """What changes while the popup is open.

    The selected entry (None: none), the sliders' values, by entry index, and
    how far a popup taller than its display is scrolled (points).
    """

    selected: int | None = None
    values: dict[int, float] = field(default_factory=dict)
    scroll: float = 0.0

    def value(self, entries: Sequence[Entry], index: int) -> float:
        """Slider `index`'s value: as dragged, else its entry's own."""
        entry = entries[index]
        assert isinstance(entry, Slider)
        return self.values.get(index, entry.value)


def selectable(entry: Entry) -> bool:
    """Whether the selection can rest on an entry.

    An item with an action, a slider or a submenu (not a heading or a
    separator).
    """
    if isinstance(entry, Item):
        return entry.action is not None
    return isinstance(entry, (Slider, Submenu))


@dataclass(frozen=True)
class PopupStyle:
    """The base of every popup style.

    A widget's `popup` option takes one. Styles are frozen dataclasses:
    `style.replace(foreground=...)` makes a changed copy.
    """

    def replace(self, **changes: Any) -> Any:
        """A copy with `changes` (checked like the original)."""
        return dataclasses.replace(self, **changes)


@dataclass(frozen=True)
class NativeStyle(PopupStyle):
    """The standard macOS menu: macOS decides how it looks."""


@dataclass(frozen=True)
class DrawnStyle(PopupStyle):
    """A popup macintile draws itself.

    A subclass fills in `layout` and `draw`; macintile does the rest.
    """

    def layout(self, entries: Sequence[Entry], measure: Measure) -> Layout:
        """The popup's size and each entry's `Row`.

        Entries without a row can't be clicked.
        """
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

    def at_depth(self, depth: int) -> DrawnStyle:
        """The style of a menu `depth` submenus deep (0 the menu itself).

        Itself, unless it changes with depth (`RetroStyle`'s `icon_size`).
        """
        return self


# -- behaviour, the same for every drawn style -------------------------------

SLIDER_STEP = 0.05  # a slider's change per arrow key


@dataclass(frozen=True)
class Effect:
    """What an event asks of the panel.

    Attributes:
        redraw: Redraw it.
        close: Close the popup (and its submenus and the menus it opened from).
        run: An action to run, after closing, as a menu does.
        open: Open the submenu of this entry.
        delay: Open it after a moment: the pointer may only be passing over.
        close_child: Close its open submenu.
        back: Close this submenu, back to the menu it opened from.
    """

    redraw: bool = False
    close: bool = False
    run: Callable[[], Any] | None = None
    open: int | None = None
    delay: bool = False
    close_child: bool = False
    back: bool = False


class Controller:
    """A drawn popup's behaviour.

    Which entry is selected, what a click, a drag or a key does. Events come
    in, in the popup's points (y down); `Effect` s go out.
    """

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
        """Scroll by `dy` points (down positive), within the layout.

        An open submenu closes (its line moved).
        """
        top = max(0.0, self.layout.h - self.visible_h)
        new = min(top, max(0.0, self.state.scroll + dy))
        if new == self.state.scroll:
            return Effect()
        self.state.scroll = new
        return Effect(redraw=True, close_child=True)

    def _reveal(self, index: int) -> None:
        """Scroll so entry `index` shows.

        All the way to the top or bottom for the first or last, so the border
        shows too.
        """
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
        """The row at the point, or None."""
        for row in self.layout.rows:
            r = row.rect
            if r.x <= x < r.right and r.y <= y < r.bottom:
                return row
        return None

    def hover(self, x: float, y: float) -> Effect:
        """The pointer moved to the point: select the line under it.

        A submenu's line opens its submenu after a moment; leaving towards an
        open submenu keeps its line selected.
        """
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
        """A click at the point: pick an item, open a submenu, or drag."""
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
        """The pointer moved with the button down: move the slider."""
        if self._dragging is None:
            return Effect()
        row = next(r for r in self.layout.rows if r.index == self._dragging)
        return self._set_from(row, x)

    def release(self) -> Effect:
        """The button was let go: end a slider's drag."""
        self._dragging = None
        return Effect()

    def key(self, name: str) -> Effect:
        """A key: "up", "down", "left", "right", "return", "escape".

        In a submenu, Escape and left (off a slider) go back to its menu.
        """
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
        """Select the first entry that can be.

        A submenu opened from the keyboard starts there.
        """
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
    last_row: float = 0.0,
) -> tuple[float, float]:
    """Where a submenu goes: right of its menu, level with its line.

    Up from the line if it doesn't fit below it; left of the menu if it doesn't
    fit on the right; kept on the screen. Y down.

    Args:
        size: The submenu's size.
        parent: The menu it opens from.
        row: The line it opens from.
        first_row: Points from its top to its first line.
        screen: The display's usable area.
        last_row: Points from its bottom to its last line.

    Returns:
        Its top-left, in screen coordinates.
    """
    w, h = size
    x, y = parent.right, row.y - first_row
    if screen is not None:
        if x + w > screen.right:
            x = max(screen.x, parent.x - w)
        if y + h > screen.bottom:
            y = row.bottom + last_row - h
        y = max(screen.y, min(y, screen.bottom - h))
    return x, y


def place(
    size: tuple[float, float],
    anchor: Rect | None,
    pointer: tuple[float, float],
    screen: Rect | None,
) -> tuple[float, float]:
    """Where a popup goes.

    Under the widget's bottom-left, or over its top-left if it doesn't fit
    under it and there's more room above (a bottom bar); without a widget, at
    the pointer. Kept on the screen. Y down.

    Args:
        size: The popup's size.
        anchor: The widget. None: none.
        pointer: Where the pointer is.
        screen: The display's usable area.

    Returns:
        Its top-left, in screen coordinates.
    """
    w, h = size
    x, y = (anchor.x, anchor.bottom) if anchor is not None else pointer
    if anchor and screen and opens_up(h, anchor, screen):
        y = anchor.y - h
    if screen is not None:
        x = max(screen.x, min(x, screen.right - w))
        y = max(screen.y, min(y, screen.bottom - h))
    return x, y


CORNERS = ("top_left", "top_right", "bot_left", "bot_right")
MARGIN = 10.0  # points between a popup in a corner and the edges


@dataclass(frozen=True)
class Spot:
    """Where a popup goes when it is told where: `show_popup`'s `at`.

    Attributes:
        at: "center", one of `CORNERS`, or its top-left from the display's:
            (x, y), points.
        frame: The whole display, in screen coordinates.
        usable: The display without its bars, where the center and the corners
            are.
        margin: Points between a popup in a corner and the edges.
        clear: The display without the Dock only, which a popup at a point is
            kept in. None: the whole display.
    """

    at: str | tuple[float, float]
    frame: Rect
    usable: Rect
    margin: float = MARGIN
    clear: Rect | None = None

    @property
    def room(self) -> Rect:
        """What the popup is kept in."""
        if isinstance(self.at, str):
            return self.usable
        return self.clear or self.frame

    def place(self, w: float, h: float) -> tuple[float, float]:
        """The top-left of a popup `w` x `h`, kept on the display."""
        room = self.room
        if self.at in CORNERS:
            top, left = self.at in CORNERS[:2], self.at in CORNERS[::2]
            x = room.x + self.margin if left else room.right - self.margin - w
            y = room.y + self.margin if top else room.bottom - self.margin - h
        elif isinstance(self.at, str):
            cx, cy = room.center
            x, y = round(cx - w / 2), round(cy - h / 2)
        else:
            x, y = self.frame.x + self.at[0], self.frame.y + self.at[1]
        x = max(room.x, min(x, room.right - w))
        return x, max(room.y, min(y, room.bottom - h))


def check_at(at: object) -> str | tuple[float, float]:
    """A popup's `at`: "center", one of `CORNERS`, or two numbers.

    Raises:
        ValueError: Something else.
    """
    if isinstance(at, str) and at in ("center", *CORNERS):
        return at
    if (
        isinstance(at, (tuple, list))
        and len(at) == 2
        and all(
            isinstance(v, (int, float))
            and not isinstance(v, bool)
            and math.isfinite(v)
            for v in at
        )
    ):
        return float(at[0]), float(at[1])
    raise ValueError(
        f"show_popup: at must be 'center', {', '.join(map(repr, CORNERS))} "
        f"or (x, y), not {at!r}"
    )


def opens_up(h: float, anchor: Rect, screen: Rect) -> bool:
    """Whether a popup opens up from its widget.

    It does if it doesn't fit below it, and there's more room above.

    Args:
        h: The popup's height.
        anchor: The widget.
        screen: The display's usable area.
    """
    below = screen.bottom - anchor.bottom
    return h > below and anchor.y - screen.y > below


def has_checks(entries: Sequence[Entry]) -> bool:
    """Whether any item is checked.

    A style may keep room for the mark only then.
    """
    return any(isinstance(e, Item) and e.checked for e in entries)
