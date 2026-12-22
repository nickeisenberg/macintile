"""Columns layout.

Behaviour modelled on qtile's `Columns` layout (https://github.com/qtile/qtile,
MIT licence) and reimplemented for macintile: the screen is split into columns;
each column shows its windows split vertically, or stacked (one at a time).
Widths and heights are relative weights where 100 is "normal size".
"""

from __future__ import annotations

from collections.abc import Iterator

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


MIN_SHARE = 10  # the least a window's height or a column's width can get


def _spread(delta: int, shares: list[int]) -> list[int]:
    """`shares` with `delta` spread evenly over them, as in qtile.

    But none ends below `MIN_SHARE` (qtile's go below zero): what that takes
    comes from the largest.
    """
    n = len(shares)
    each = int(delta / n)
    out = [s + each for s in shares]
    out[0] += delta - each * n
    short = sum(max(0, MIN_SHARE - s) for s in out)
    out = [max(MIN_SHARE, s) for s in out]
    while short > 0:
        i = out.index(max(out))
        take = min(short, out[i] - MIN_SHARE)
        if take <= 0:
            break
        out[i] -= take
        short -= take
    return out


class _Column:
    """A column of `Columns`: its windows, their heights, split or stacked."""

    def __init__(
        self, split: bool, insert_position: int, width: int = 100
    ) -> None:
        self.clients: list[Win] = []
        self._current = 0
        self.width = width
        self.split = split
        self.insert_position = insert_position
        self.heights: dict[Win, int] = {}

    def __len__(self) -> int:
        return len(self.clients)

    def __iter__(self) -> Iterator[Win]:
        return iter(self.clients)

    def __contains__(self, client: Win) -> bool:
        return client in self.clients

    def __getitem__(self, i: int) -> Win:
        return self.clients[i]

    @property
    def current(self) -> int:
        return self._current

    @current.setter
    def current(self, i: int) -> None:
        self._current = i % len(self.clients) if self.clients else 0

    @property
    def cw(self) -> Win | None:
        return self.clients[self._current] if self.clients else None

    def focus(self, client: Win) -> None:
        self._current = self.clients.index(client)

    def add_client(self, client: Win, height: int = 100) -> None:
        pos = (
            max(0, self._current + self.insert_position) if self.clients else 0
        )
        self.clients.insert(min(pos, len(self.clients)), client)
        self._current = self.clients.index(client)
        self.heights[client] = height
        delta = 100 - height
        if delta:
            shares = _spread(delta, [self.heights[c] for c in self.clients])
            self.heights.update(zip(self.clients, shares, strict=True))

    def remove(self, client: Win) -> None:
        idx = self.clients.index(client)
        del self.clients[idx]
        if not self.clients:
            self._current = 0
        elif idx <= self._current:
            self._current = max(0, self._current - 1)
        delta = self.heights.pop(client) - 100
        if delta and self.clients:
            shares = _spread(delta, [self.heights[c] for c in self.clients])
            self.heights.update(zip(self.clients, shares, strict=True))

    def shuffle_up(self) -> None:
        """Move the current window up the column."""
        i = self._current
        if i > 0:
            self.clients[i - 1], self.clients[i] = (
                self.clients[i],
                self.clients[i - 1],
            )
            self._current = i - 1

    def shuffle_down(self) -> None:
        """Move the current window down the column."""
        i = self._current
        if i + 1 < len(self.clients):
            self.clients[i + 1], self.clients[i] = (
                self.clients[i],
                self.clients[i + 1],
            )
            self._current = i + 1

    def __repr__(self) -> str:
        return (
            f"<_Column width={self.width} split={self.split} {self.clients}>"
        )


class Columns(Layout):
    """Windows in columns, split into rows or stacked, as qtile's `Columns`.

    Column widths are in percent of an even share: 100 each.

    Args:
        margin: The gap around each window: a number, or
            `[top, right, bottom, left]`.
        margin_on_single: The gap when there is one window. None: `margin`.
        split: New columns split into rows; False stacks their windows, one
            shown at a time (`toggle_split` switches).
        num_columns: New windows open new columns until there are this many.
        grow_amount: How much the grow commands change a size, in percent.
        fair: Put a new window in the column with the fewest.
        insert_position: Where a new window goes in its column: 0 above the
            current one, 1 after it.
        wrap_focus_columns: Focus going past the last column wraps to the
            first.
        wrap_focus_rows: The same for the rows of a split column.
        wrap_focus_stacks: The same for the windows of a stacked column.
        align: Which side new columns open on: `Columns._left` or
            `Columns._right`. Ignored with `fair`.
        initial_ratio: The first column's width over the second's, when there
            are two.
        border_width: The focused window's border width in points. 0: none.
        border_focus: The focused window's border colour, `"#rrggbb"`; a list
            gives its first colour.
        border_radius: How round the border's corners are. None: each
            window's own, as macOS rounds it.
        border_normal: Accepted so a qtile config loads; not drawn.
        border_focus_stack: Accepted so a qtile config loads; not drawn.
        border_normal_stack: Accepted so a qtile config loads; not drawn.
        single_border_width: Accepted so a qtile config loads; not drawn.
        border_on_single: Accepted so a qtile config loads; not drawn.
    """

    _left = LEFT
    _right = RIGHT

    def __init__(
        self,
        *,
        margin: Margin = 0,
        margin_on_single: Margin | None = None,
        split: bool = True,
        num_columns: int = 2,
        grow_amount: int = 10,
        fair: bool = False,
        insert_position: int = 0,
        wrap_focus_columns: bool = True,
        wrap_focus_rows: bool = True,
        wrap_focus_stacks: bool = True,
        align: int = RIGHT,
        initial_ratio: float = 1,
        border_width: float = 2,
        border_focus: str | list[str] = "#881111",
        border_radius: float | None = None,
        # qtile's, accepted so a qtile config loads, but not drawn
        border_normal: str | list[str] | None = None,
        border_focus_stack: str | list[str] | None = None,
        border_normal_stack: str | list[str] | None = None,
        single_border_width: float | None = None,
        border_on_single: bool | None = None,
    ) -> None:
        super().__init__(
            border_width=border_width,
            border_focus=border_focus,
            border_radius=border_radius,
        )
        if align not in (LEFT, RIGHT):
            raise ValueError(
                "Columns: align must be Columns._left or Columns._right"
            )
        self.margin = margin
        self.margin_on_single: Margin = (
            margin if margin_on_single is None else margin_on_single
        )
        self.split = split
        self.num_columns = num_columns
        self.grow_amount = grow_amount
        self.fair = fair
        self.insert_position = insert_position
        self.wrap_focus_columns = wrap_focus_columns
        self.wrap_focus_rows = wrap_focus_rows
        self.wrap_focus_stacks = wrap_focus_stacks
        self.align = align
        self.initial_ratio = initial_ratio
        self.columns: list[_Column] = [
            _Column(self.split, self.insert_position)
        ]
        self.current = 0

    # -- model --------------------------------------------------------------

    @property
    def cc(self) -> _Column:
        return self.columns[self.current]

    @property
    def current_window(self) -> Win | None:
        return self.cc.cw

    def get_windows(self) -> list[Win]:
        return [c for col in self.columns for c in col]

    def focus(self, client: Win) -> None:
        for i, col in enumerate(self.columns):
            if client in col:
                col.focus(client)
                self.current = i
                return

    def _ratio_widths(self) -> tuple[int, int]:
        secondary = int(200 // (1 + self.initial_ratio))
        return 200 - secondary, secondary

    def add_column(self, prepend: bool = False) -> _Column:
        """Add an empty column, at the left end or the right end.

        With two columns now, they take `initial_ratio`.

        Args:
            prepend: Add it at the left end.

        Returns:
            The new column.
        """
        col = _Column(self.split, self.insert_position)
        if prepend:
            self.columns.insert(0, col)
            self.current += 1
        else:
            self.columns.append(col)
        if len(self.columns) == 2 and not self.fair:
            main, secondary = self._ratio_widths()
            self.cc.width = main
            col.width = secondary
        return col

    def remove_column(self, col: _Column) -> None:
        """Remove an empty column; the others share its width."""
        if len(self.columns) == 1:
            return
        idx = self.columns.index(col)
        del self.columns[idx]
        if idx <= self.current:
            self.current = max(0, self.current - 1)
        delta = col.width - 100
        if delta:
            shares = _spread(delta, [c.width for c in self.columns])
            for c, width in zip(self.columns, shares, strict=True):
                c.width = width

    def add_client(self, client: Win) -> None:
        col = self.cc
        if len(col) > 0 and len(self.columns) < self.num_columns:
            col = self.add_column(prepend=self.align == LEFT)
        if self.fair:
            least = min(self.columns, key=len)
            if len(least) < len(col):
                col = least
        self.current = self.columns.index(col)
        col.add_client(client)

    def remove(self, client: Win) -> Win | None:
        for col in self.columns:
            if client in col:
                col.remove(client)
                if len(col) == 0 and len(self.columns) > 1:
                    self.remove_column(col)
                break
        return self.cc.cw

    # -- geometry -----------------------------------------------------------

    def arrange(self, rect: Rect) -> list[Placement]:
        out: list[Placement] = []
        ncols = len(self.columns)
        margins = [
            self.margin_on_single
            if ncols == 1 and (len(col) == 1 or not col.split)
            else self.margin
            for col in self.columns
        ]
        xs = split(
            rect.x,
            rect.w,
            [col.width for col in self.columns],
            [
                max((min_size(c)[0] for c in col), default=0)
                + margin_sum(m)[0]
                for col, m in zip(self.columns, margins, strict=True)
            ],
        )
        for col, margin, (x, width) in zip(
            self.columns, margins, xs, strict=True
        ):
            if col.split:
                ys = split(
                    rect.y,
                    rect.h,
                    [col.heights[c] for c in col],
                    [min_size(c)[1] + margin_sum(margin)[1] for c in col],
                )
                for c, (y, height) in zip(col, ys, strict=True):
                    out.append((c, Rect(x, y, width, height).shrink(margin)))
            else:
                for c in col:
                    if c is col.cw:
                        out.append(
                            (c, Rect(x, rect.y, width, rect.h).shrink(margin))
                        )
                    else:
                        out.append((c, None))
        return out

    # -- commands (same names as qtile) -------------------------------------

    def toggle_split(self) -> None:
        """Split the current column into rows, or stack its windows."""
        self.cc.split = not self.cc.split

    def left(self) -> None:
        """Focus the column to the left."""
        if self.wrap_focus_columns:
            if len(self.columns) > 1:
                self.current = (self.current - 1) % len(self.columns)
        elif self.current > 0:
            self.current -= 1

    def right(self) -> None:
        """Focus the column to the right."""
        if self.wrap_focus_columns:
            if len(self.columns) > 1:
                self.current = (self.current + 1) % len(self.columns)
        elif self.current + 1 < len(self.columns):
            self.current += 1

    def _wrap(self, col: _Column) -> bool:
        return self.wrap_focus_rows if col.split else self.wrap_focus_stacks

    def up(self) -> None:
        """Focus the window above, in the current column."""
        col = self.cc
        if self._wrap(col):
            if len(col) > 1:
                col.current -= 1
        elif col.current > 0:
            col.current -= 1

    def down(self) -> None:
        """Focus the window below, in the current column."""
        col = self.cc
        if self._wrap(col):
            if len(col) > 1:
                col.current += 1
        elif col.current < len(col) - 1:
            col.current += 1

    def next(self) -> None:
        """Focus the next window: down the column, then the next column."""
        if self.cc.split and self.cc.current < len(self.cc) - 1:
            self.cc.current += 1
        else:
            self.current = (self.current + 1) % len(self.columns)
            if self.cc.split:
                self.cc.current = 0

    def previous(self) -> None:
        """Focus the previous window: up the column, then the previous one."""
        if self.cc.split and self.cc.current > 0:
            self.cc.current -= 1
        else:
            self.current = (self.current - 1) % len(self.columns)
            if self.cc.split:
                self.cc.current = len(self.cc) - 1

    def shuffle_left(self) -> None:
        """Move the current window into the column to the left.

        From the first column, it gets a new column of its own, unless it is
        alone in its column already.
        """
        cur = self.cc
        client = cur.cw
        if client is None:
            return
        if self.current > 0:
            self.current -= 1
            self.cc.add_client(client, cur.heights[client])
            cur.remove(client)
            if len(cur) == 0:
                self.remove_column(cur)
        elif len(cur) > 1:
            new = self.add_column(prepend=True)
            new.add_client(client, cur.heights[client])
            cur.remove(client)
            self.current = 0

    def shuffle_right(self) -> None:
        """Move the current window into the column to the right.

        From the last column, it gets a new column of its own, unless it is
        alone in its column already.
        """
        cur = self.cc
        client = cur.cw
        if client is None:
            return
        if self.current + 1 < len(self.columns):
            self.current += 1
            self.cc.add_client(client, cur.heights[client])
            cur.remove(client)
            if len(cur) == 0:
                self.remove_column(cur)
        elif len(cur) > 1:
            new = self.add_column()
            new.add_client(client, cur.heights[client])
            cur.remove(client)
            self.current = len(self.columns) - 1

    def shuffle_up(self) -> None:
        """Move the current window up its column."""
        self.cc.shuffle_up()

    def shuffle_down(self) -> None:
        """Move the current window down its column."""
        self.cc.shuffle_down()

    def grow_left(self) -> None:
        """Move the current column's left edge left.

        From the first column: its right edge.
        """
        g = self.grow_amount
        if self.current > 0:
            if self.columns[self.current - 1].width > g:
                self.columns[self.current - 1].width -= g
                self.cc.width += g
        elif len(self.columns) > 1 and self.columns[0].width > g:
            self.columns[1].width += g
            self.cc.width -= g

    def grow_right(self) -> None:
        """Move the current column's right edge right.

        From the last column: its left edge.
        """
        g = self.grow_amount
        if self.current + 1 < len(self.columns):
            if self.columns[self.current + 1].width > g:
                self.columns[self.current + 1].width -= g
                self.cc.width += g
        elif len(self.columns) > 1 and self.cc.width > g:
            self.cc.width -= g
            self.columns[self.current - 1].width += g

    def grow_up(self) -> None:
        """Move the current window's top edge up.

        From the top window: its bottom edge.
        """
        col, g = self.cc, self.grow_amount
        if col.current > 0:
            prev = col[col.current - 1]
            if col.heights[prev] > g:
                col.heights[prev] -= g
                col.heights[col.cw] += g
        elif len(col) > 1 and col.heights[col.cw] > g:
            col.heights[col[1]] += g
            col.heights[col.cw] -= g

    def grow_down(self) -> None:
        """Move the current window's bottom edge down.

        From the bottom window: its top edge.
        """
        col, g = self.cc, self.grow_amount
        if col.current + 1 < len(col):
            nxt = col[col.current + 1]
            if col.heights[nxt] > g:
                col.heights[nxt] -= g
                col.heights[col.cw] += g
        elif len(col) > 1 and col.heights[col.cw] > g:
            col.heights[col[col.current - 1]] += g
            col.heights[col.cw] -= g

    def normalize(self) -> None:
        """Give every column, and every window in it, an even share."""
        for col in self.columns:
            for c in col:
                col.heights[c] = 100
            col.width = 100

    def reset(self) -> None:
        """`normalize`, and two columns back to `initial_ratio`."""
        if self.initial_ratio == 1 or len(self.columns) == 1 or self.fair:
            self.normalize()
            return
        main, secondary = self._ratio_widths()
        if self.align == RIGHT:
            self.columns[0].width, self.columns[1].width = main, secondary
        else:
            self.columns[-1].width, self.columns[-2].width = main, secondary

    def _swap_column(self, src: int, dst: int) -> None:
        self.columns[src], self.columns[dst] = (
            self.columns[dst],
            self.columns[src],
        )
        self.current = dst

    def swap_column_left(self) -> None:
        """Swap the current column with the one to its left, wrapping."""
        src = self.current
        self._swap_column(src, src - 1 if src > 0 else len(self.columns) - 1)

    def swap_column_right(self) -> None:
        """Swap the current column with the one to its right, wrapping."""
        src = self.current
        self._swap_column(src, src + 1 if src < len(self.columns) - 1 else 0)
