"""MonadTall layout.

Behaviour modelled on qtile's `MonadTall` (https://github.com/qtile/qtile,
MIT licence), itself after xmonad's Tall: one main window takes a share of
the screen (`ratio`) on one side, the rest share a column on the other::

    ┌───────────┬──────┐
    │           │  2   │
    │   main    ├──────┤
    │           │  3   │
    └───────────┴──────┘

Window 0 of `clients` is the main one. Secondary windows' heights are
relative weights (100 is "normal size"); sizes in points (`change_size`,
`min_secondary_size`) are turned into weights using the height last laid
out.
"""

from __future__ import annotations

from typing import Literal

from macintile.geometry import Margin, Rect
from macintile.layout.base import (
    Layout,
    Placement,
    Win,
    margin_sum,
    min_size,
    split,
)

LEFT = 0
RIGHT = 1

NewClientPosition = Literal["after_current", "before_current", "top", "bottom"]


class MonadTall(Layout):
    """A main window and a column of secondary ones, as qtile's `MonadTall`.

    Args:
        margin: The gap around each window: a number, or
            `[top, right, bottom, left]`.
        single_margin: The gap when there is one window. None: `margin`.
        ratio: The main window's share of the width.
        min_ratio: The smallest `ratio` may get.
        max_ratio: The largest `ratio` may get.
        change_ratio: How much `grow_main` and `shrink_main` change `ratio`.
        change_size: How much `grow` and `shrink` resize a secondary window,
            in points.
        min_secondary_size: How small a secondary window may get, in points.
        align: The main window's side: `MonadTall._left` or
            `MonadTall._right`.
        new_client_position: Where a new window goes: `"after_current"`,
            `"before_current"`, `"top"` (it becomes the main one) or
            `"bottom"`.
        border_width: The focused window's border width in points. 0: none.
        border_focus: The focused window's border colour, `"#rrggbb"`; a list
            gives its first colour.
        border_radius: How round the border's corners are. None: each
            window's own, as macOS rounds it.
        border_normal: Accepted so a qtile config loads; not drawn.
        single_border_width: Accepted so a qtile config loads; not drawn.
    """

    _left = LEFT
    _right = RIGHT

    def __init__(
        self,
        *,
        margin: Margin = 0,
        single_margin: Margin | None = None,
        ratio: float = 0.5,
        min_ratio: float = 0.25,
        max_ratio: float = 0.75,
        change_ratio: float = 0.05,
        change_size: float = 20,
        min_secondary_size: float = 85,
        align: int = LEFT,
        new_client_position: NewClientPosition = "after_current",
        border_width: float = 2,
        border_focus: str | list[str] = "#ff0000",
        border_radius: float | None = None,
        # qtile's, accepted so a qtile config loads, but not drawn
        border_normal: str | list[str] | None = None,
        single_border_width: float | None = None,
    ) -> None:
        super().__init__(
            border_width=border_width,
            border_focus=border_focus,
            border_radius=border_radius,
        )
        if align not in (LEFT, RIGHT):
            raise ValueError(
                "MonadTall: align must be MonadTall._left or MonadTall._right"
            )
        if new_client_position not in (
            "after_current",
            "before_current",
            "top",
            "bottom",
        ):
            raise ValueError(
                f"MonadTall: bad new_client_position {new_client_position!r}"
            )
        if not 0 < min_ratio <= ratio <= max_ratio < 1:
            raise ValueError(
                "MonadTall: needs 0 < min_ratio <= ratio <= max_ratio < 1"
            )
        self.margin = margin
        self.single_margin: Margin = (
            margin if single_margin is None else single_margin
        )
        self.ratio = self.initial_ratio = ratio
        self.min_ratio = min_ratio
        self.max_ratio = max_ratio
        self.change_ratio = change_ratio
        self.change_size = change_size
        self.min_secondary_size = min_secondary_size
        self.align = align
        self.new_client_position = new_client_position
        self.clients: list[Win] = []
        self.sizes: dict[Win, float] = {}  # secondary windows' weights
        self.current = 0
        self._last_secondary: Win | None = None  # to go back to from main
        self._height = 1000.0  # last laid-out height, for sizes in points

    # -- model --------------------------------------------------------------

    @property
    def current_window(self) -> Win | None:
        return self.clients[self.current] if self.clients else None

    def get_windows(self) -> list[Win]:
        return list(self.clients)

    def focus(self, client: Win) -> None:
        if client in self.clients:
            self._set_current(self.clients.index(client))

    def _set_current(self, idx: int) -> None:
        self.current = idx
        if idx > 0:
            self._last_secondary = self.clients[idx]

    def add_client(self, client: Win) -> None:
        pos = self.new_client_position
        if not self.clients or pos == "top":
            idx = 0
        elif pos == "bottom":
            idx = len(self.clients)
        elif pos == "before_current":
            idx = self.current
        else:
            idx = self.current + 1
        self.clients.insert(idx, client)
        self.sizes[client] = 100
        self._set_current(idx)

    def remove(self, client: Win) -> Win | None:
        if client not in self.clients:
            return self.current_window
        idx = self.clients.index(client)
        del self.clients[idx]
        self.sizes.pop(client, None)
        if self._last_secondary is client:
            self._last_secondary = None
        if idx < self.current:
            self.current -= 1
        self.current = max(0, min(self.current, len(self.clients) - 1))
        return self.current_window

    # -- geometry -----------------------------------------------------------

    def arrange(self, rect: Rect) -> list[Placement]:
        self._height = rect.h
        if not self.clients:
            return []
        if len(self.clients) == 1:
            return [(self.clients[0], rect.shrink(self.single_margin))]
        mw, mh = margin_sum(self.margin)
        secondary = self.clients[1:]
        main_min = min_size(self.clients[0])[0] + mw
        stack_min = max(min_size(c)[0] for c in secondary) + mw
        main_w = int(rect.w * self.ratio)
        # each side at least its windows' minimum width, if both fit
        main_w = max(main_w, int(main_min))
        main_w = min(main_w, max(int(rect.w - stack_min), int(main_min)))
        stack_w = rect.w - main_w
        if self.align == LEFT:
            main_x, stack_x = rect.x, rect.x + main_w
        else:
            main_x, stack_x = rect.x + stack_w, rect.x
        out: list[Placement] = [
            (
                self.clients[0],
                Rect(main_x, rect.y, main_w, rect.h).shrink(self.margin),
            )
        ]
        ys = split(
            rect.y,
            rect.h,
            [self.sizes[c] for c in secondary],
            [min_size(c)[1] + mh for c in secondary],
        )
        for c, (y, h) in zip(secondary, ys, strict=True):
            out.append((c, Rect(stack_x, y, stack_w, h).shrink(self.margin)))
        return out

    # -- resizing helpers ---------------------------------------------------

    def _points(self) -> float:
        """Weight per point of height in the secondary column."""
        total = sum(self.sizes[c] for c in self.clients[1:])
        return total / self._height if self._height else 0

    def _transfer(self, src: Win, dst: Win, points: float) -> None:
        """Move up to `points` of height from `src` to `dst`.

        Leaving `src` at least `min_secondary_size`.
        """
        per = self._points()
        floor = self.min_secondary_size * per
        amount = min(points * per, self.sizes[src] - floor)
        if amount > 0:
            self.sizes[src] -= amount
            self.sizes[dst] += amount

    def _set_ratio(self, ratio: float) -> None:
        self.ratio = min(self.max_ratio, max(self.min_ratio, ratio))

    # -- commands (qtile's names, plus Columns' so the same keys work) ------

    def left(self) -> None:
        """Focus the window to the left.

        The main one, or from it the secondary one last focused.
        """
        self._toward_side(LEFT)

    def right(self) -> None:
        """Focus the window to the right.

        The main one, or from it the secondary one last focused.
        """
        self._toward_side(RIGHT)

    def _toward_side(self, side: int) -> None:
        if len(self.clients) < 2:
            return
        if self.current > 0 and side == self.align:
            self._set_current(0)
        elif self.current == 0 and side != self.align:
            self._set_current(self._secondary_index())

    def _secondary_index(self) -> int:
        """The secondary window to go to from the main one.

        The last focused, else the top one.
        """
        last = self._last_secondary
        if last in self.clients and self.clients.index(last) > 0:
            return self.clients.index(last)
        return 1

    def up(self) -> None:
        """Focus the window before: the one above, or the main one."""
        if self.current > 0:
            self._set_current(self.current - 1)

    def down(self) -> None:
        """Focus the window after: the one below."""
        if self.current < len(self.clients) - 1:
            self._set_current(self.current + 1)

    def next(self) -> None:
        """Focus the next window, wrapping around."""
        if self.clients:
            self._set_current((self.current + 1) % len(self.clients))

    def previous(self) -> None:
        """Focus the previous window, wrapping around."""
        if self.clients:
            self._set_current((self.current - 1) % len(self.clients))

    def _swap(self, a: int, b: int) -> None:
        cl = self.clients
        cl[a], cl[b] = cl[b], cl[a]
        if 0 in (a, b):  # the window that left main is the one to go back to
            self._last_secondary = cl[max(a, b)]
        self._set_current(b)

    def shuffle_up(self) -> None:
        """Swap the focused window with the one before it."""
        if self.current > 0:
            self._swap(self.current, self.current - 1)

    def shuffle_down(self) -> None:
        """Swap the focused window with the one after it."""
        if self.current < len(self.clients) - 1:
            self._swap(self.current, self.current + 1)

    def swap_left(self) -> None:
        """Swap with the window to the left (main and secondary)."""
        self._swap_toward(LEFT)

    def swap_right(self) -> None:
        """Swap with the window to the right (main and secondary)."""
        self._swap_toward(RIGHT)

    def _swap_toward(self, side: int) -> None:
        if len(self.clients) < 2:
            return
        if self.current > 0 and side == self.align:
            self._swap(self.current, 0)
        elif self.current == 0 and side != self.align:
            self._swap(0, self._secondary_index())

    shuffle_left = swap_left
    shuffle_right = swap_right

    def swap_main(self) -> None:
        """Make the focused window the main one.

        From the main one: swap it with the secondary one last focused.
        """
        if len(self.clients) < 2:
            return
        if self.current > 0:
            self._swap(self.current, 0)
        else:
            self._swap(0, self._secondary_index())
            self._set_current(0)

    def flip(self) -> None:
        """Move the main window to the other side."""
        self.align = RIGHT if self.align == LEFT else LEFT

    def grow_main(self) -> None:
        """Widen the main window by `change_ratio`."""
        self._set_ratio(self.ratio + self.change_ratio)

    def shrink_main(self) -> None:
        """Narrow the main window by `change_ratio`."""
        self._set_ratio(self.ratio - self.change_ratio)

    def set_ratio(self, ratio: float) -> None:
        """Set the main window's share of the width.

        Args:
            ratio: 0..1, kept within `min_ratio` and `max_ratio`.
        """
        self._set_ratio(ratio)

    def grow(self) -> None:
        """Grow the focused window.

        The main one's share, or a secondary one's height, taken from the
        others.
        """
        if self.current == 0:
            self.grow_main()
            return
        me = self.clients[self.current]
        for other in self.clients[1:]:
            if other is not me:
                self._transfer(other, me, self.change_size)

    def shrink(self) -> None:
        """Shrink the focused window.

        The main one's share, or a secondary one's height, given to the others.
        """
        if self.current == 0:
            self.shrink_main()
            return
        me = self.clients[self.current]
        others = [c for c in self.clients[1:] if c is not me]
        if not others:
            return
        for other in others:
            self._transfer(me, other, self.change_size / len(others))

    def grow_left(self) -> None:
        """Move the edge between main and secondary windows left."""
        if self.align == RIGHT:
            self.grow_main()
        else:
            self.shrink_main()

    def grow_right(self) -> None:
        """Move the edge between main and secondary windows right."""
        if self.align == LEFT:
            self.grow_main()
        else:
            self.shrink_main()

    def grow_up(self) -> None:
        """Grow a secondary window upwards.

        The top one shrinks from below instead.
        """
        i = self.current
        if i == 0 or len(self.clients) < 3:
            return
        me = self.clients[i]
        if i > 1:
            self._transfer(self.clients[i - 1], me, self.change_size)
        else:
            self._transfer(me, self.clients[i + 1], self.change_size)

    def grow_down(self) -> None:
        """Grow a secondary window downwards.

        The bottom one shrinks from above instead.
        """
        i = self.current
        if i == 0 or len(self.clients) < 3:
            return
        me = self.clients[i]
        if i < len(self.clients) - 1:
            self._transfer(self.clients[i + 1], me, self.change_size)
        else:
            self._transfer(me, self.clients[i - 1], self.change_size)

    def maximize(self) -> None:
        """Make the focused window as large as it may get."""
        if self.current == 0:
            self.ratio = self.max_ratio
            return
        me = self.clients[self.current]
        for other in self.clients[1:]:
            if other is not me:
                self._transfer(other, me, self._height)

    def normalize(self) -> None:
        """Give the secondary windows equal heights."""
        for c in self.clients:
            self.sizes[c] = 100

    def reset(self) -> None:
        """`normalize`, and the main window back to `ratio`."""
        self.normalize()
        self.ratio = self.initial_ratio
