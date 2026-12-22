"""Popup styles drawn on a character grid, like a terminal program.

`GridStyle` lays the menu out one entry per line, in cells the size of
one character of its (monospaced) font, and hands its subclasses a
`Grid` to draw on in cells. A grid style fills in:

- `entry_width`: how many cells an entry's content takes;
- `draw_frame`: the background and border;
- `draw_item`, `draw_separator`, `draw_slider`, `draw_submenu`:
  one line each;
- `slider_track`: which cells of a slider's line are its track.

`TerminalStyle` and `FlatStyle` are the built-in grid styles.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from macintile.canvas import Canvas
from macintile.color import RGBA
from macintile.geometry import Rect
from macintile.options import (
    check_choice,
    check_colour,
    check_font,
    check_number,
)
from macintile.popup import Entry, Item, Separator, Slider, Submenu
from macintile.popupstyle.base import (
    DrawnStyle,
    Layout,
    Measure,
    Row,
    State,
    has_checks,
)

# A border's characters: top-left, top-right, bottom-left, bottom-right,
# horizontal, vertical, and a separator's left and right ends.
BORDERS: dict[str, str] = {
    "single": "┌┐└┘─│├┤",
    "double": "╔╗╚╝═║╠╣",
    "rounded": "╭╮╰╯─│├┤",
    "heavy": "┏┓┗┛━┃┣┫",
    "ascii": "++++-|++",
}
BORDER_STYLES = (*BORDERS, "none")


SHORTCUT_GAP = 3  # cells, at least, between a title and a shortcut


def cells(s: str) -> int:
    """The cells `s` takes on a grid.

    Two for a wide character (CJK, most emoji), none for a combining one, one
    for the rest.
    """
    n = 0
    for ch in s:
        if unicodedata.combining(ch):
            continue
        n += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return n


def shortcut_cells(item: Item) -> int:
    """The cells an item's shortcut takes, and the room before it."""
    return cells(item.shortcut) + SHORTCUT_GAP if item.shortcut else 0


CURSORS = ("block", "arrow", "underline")


@dataclass(frozen=True)
class GridMetrics:
    """A grid layout's `Layout.data`.

    The cell size, the grid's size in cells, where the content starts (after
    border and padding), and the points left free over and under the grid.
    """

    cell_w: float
    cell_h: float
    cols: int
    lines: int
    inset: int  # cells of border and padding on each side
    margin: float = 0.0  # points over the first line, and under the last


class Grid:
    """Drawing in cells: `line` from the top, `col` from the left."""

    def __init__(
        self,
        canvas: Canvas,
        metrics: GridMetrics,
        font: str | None,
        fontsize: float,
    ) -> None:
        self.canvas = canvas
        self.m = metrics
        self.font = font
        self.fontsize = fontsize

    @property
    def cols(self) -> int:
        return self.m.cols

    @property
    def lines(self) -> int:
        return self.m.lines

    def text(
        self,
        line: int,
        col: int,
        s: str,
        color: RGBA,
        background: RGBA | None = None,
    ) -> None:
        """Draw `s` from (line, col), each character in its own cell.

        Two for a wide one, so box and block characters line up whatever the
        font makes of them.
        """
        if background is not None:
            self.fill(line, col, cells(s), 1, background)
        m = self.m
        at = col
        for ch in s:
            if ch != " ":
                self.canvas.text(
                    at * m.cell_w,
                    m.margin + line * m.cell_h,
                    ch,
                    color,
                    self.font,
                    self.fontsize,
                )
            at += cells(ch)

    def fill(self, line: int, col: int, w: int, h: int, color: RGBA) -> None:
        m = self.m
        self.canvas.rect(
            col * m.cell_w,
            m.margin + line * m.cell_h,
            w * m.cell_w,
            h * m.cell_h,
            color,
        )

    def background(self, color: RGBA) -> None:
        """Fill the whole popup, with the margin over and under the grid."""
        m = self.m
        height = m.lines * m.cell_h + 2 * m.margin
        self.canvas.rect(0, 0, m.cols * m.cell_w, height, color)

    def underline(self, line: int, col: int, w: int, color: RGBA) -> None:
        m = self.m
        y = m.margin + (line + 1) * m.cell_h - 1
        self.canvas.line(col * m.cell_w, y, (col + w) * m.cell_w, y, color)

    def box(
        self, line: int, col: int, w: int, h: int, chars: str, color: RGBA
    ) -> None:
        """A border of `w` x `h` cells drawn with `chars` (as in `BORDERS`)."""
        tl, tr, bl, br, horiz, vert = chars[:6]
        self.text(line, col, tl + horiz * (w - 2) + tr, color)
        for i in range(1, h - 1):
            self.text(line + i, col, vert, color)
            self.text(line + i, col + w - 1, vert, color)
        self.text(line + h - 1, col, bl + horiz * (w - 2) + br, color)

    def rect(self, line: int, col: int, w: int) -> Rect:
        """A run of `w` cells on a line, in points."""
        m = self.m
        return Rect(
            col * m.cell_w,
            m.margin + line * m.cell_h,
            w * m.cell_w,
            m.cell_h,
        )


@dataclass(frozen=True)
class GridStyle(DrawnStyle):
    """A drawn style on a character grid; see the module's docstring.

    Args:
        font: A monospaced font.
        fontsize: Points.
        padding: Cells between the border and the text.
    """

    font: str | None = "Menlo"
    fontsize: float = 13
    padding: int = 1  # cells between the border and the text

    def __post_init__(self) -> None:
        check_font(self.name, self.font, self.fontsize)
        check_number(self.name, "padding", self.padding, whole=True)

    @property
    def name(self) -> str:
        return type(self).__name__

    # -- what a grid style fills in -----------------------------------------

    def border_cells(self) -> int:
        """Cells of border on each side (0 or 1)."""
        return 0

    def margin(self, cell_h: float) -> float:
        """Points left free over the first line, and under the last.

        A style that has any fills it with `Grid.background`.
        """
        return 0.0

    def entry_width(self, entry: Entry, entries: Sequence[Entry]) -> int:
        """Cells an entry's content takes."""
        if isinstance(entry, Item):
            return cells(entry.title) + shortcut_cells(entry)
        if isinstance(entry, Submenu):
            return cells(entry.title) + 2
        return 0

    def slider_track(
        self, col: int, width: int, entries: Sequence[Entry]
    ) -> tuple[int, int]:
        """Where a slider's track is in its line.

        Args:
            col: The first cell of the line's content.
            width: The content's width in cells.
            entries: The popup's entries.

        Returns:
            The track's first cell and its number of cells.
        """
        return col, width

    def draw_frame(self, grid: Grid) -> None:
        """The background and border."""

    def draw_item(
        self,
        grid: Grid,
        line: int,
        col: int,
        width: int,
        item: Item,
        entries: Sequence[Entry],
        selected: bool,
    ) -> None:
        """An item on `line`, its content from `col`, `width` wide."""

    def draw_separator(
        self, grid: Grid, line: int, col: int, width: int
    ) -> None:
        """A separator on `line`."""

    def draw_slider(
        self,
        grid: Grid,
        line: int,
        col: int,
        width: int,
        slider: Slider,
        value: float,
        entries: Sequence[Entry],
        selected: bool,
    ) -> None:
        """A slider at `value` (its live value) on `line`."""

    def draw_submenu(
        self,
        grid: Grid,
        line: int,
        col: int,
        width: int,
        submenu: Submenu,
        entries: Sequence[Entry],
        selected: bool,
    ) -> None:
        """A line that opens a submenu: its title, and a mark that it does."""

    # -- the layout and drawing they share ----------------------------------

    def layout(self, entries: Sequence[Entry], measure: Measure) -> Layout:
        cell_w, cell_h = measure("M", self.font, self.fontsize)
        inset = self.border_cells() + self.padding
        content = max(
            (self.entry_width(e, entries) for e in entries), default=0
        )
        cols = content + 2 * inset
        border = self.border_cells()
        lines = len(entries) + 2 * border
        margin = self.margin(cell_h)
        metrics = GridMetrics(cell_w, cell_h, cols, lines, inset, margin)
        rows = []
        for i, entry in enumerate(entries):
            y = margin + (border + i) * cell_h
            run = Rect(
                border * cell_w,
                y,
                (cols - 2 * border) * cell_w,
                cell_h,
            )
            track = None
            if isinstance(entry, Slider):
                start, w = self.slider_track(inset, content, entries)
                track = Rect(start * cell_w, y, w * cell_w, cell_h)
            rows.append(Row(i, run, track))
        height = lines * cell_h + 2 * margin
        return Layout(cols * cell_w, height, tuple(rows), metrics)

    def draw(
        self,
        canvas: Canvas,
        entries: Sequence[Entry],
        layout: Layout,
        state: State,
    ) -> None:
        metrics: GridMetrics = layout.data
        grid = Grid(canvas, metrics, self.font, self.fontsize)
        self.draw_frame(grid)
        width = metrics.cols - 2 * metrics.inset
        border = self.border_cells()
        for i, entry in enumerate(entries):
            line = border + i
            selected = state.selected == i
            if isinstance(entry, Item):
                self.draw_item(
                    grid, line, metrics.inset, width, entry, entries, selected
                )
            elif isinstance(entry, Separator):
                self.draw_separator(grid, line, metrics.inset, width)
            elif isinstance(entry, Submenu):
                self.draw_submenu(
                    grid, line, metrics.inset, width, entry, entries, selected
                )
            elif isinstance(entry, Slider):
                self.draw_slider(
                    grid,
                    line,
                    metrics.inset,
                    width,
                    entry,
                    state.value(entries, i),
                    entries,
                    selected,
                )
            else:  # an entry kind this style doesn't know: its text
                grid.text(
                    line, metrics.inset, str(entry)[:width], (1, 1, 1, 1)
                )


@dataclass(frozen=True)
class TerminalStyle(GridStyle):
    """A terminal look: a box-drawn border, a block cursor, `[████░░]` sliders.

    Example:
        `TerminalStyle(foreground="#c0caf5", background="#1a1b26")`

    Args:
        foreground: The text colour.
        background: The background colour.
        dim: The colour of headings.
        highlight: The colour of the selected line's cursor.
        cursor: How the selected line is shown: "block" (the line inverted),
            "arrow" (a `>` before it) or "underline".
        border: The border's colour.
        border_style: "single", "double", "rounded", "heavy", "ascii" or
            "none".
        check: The mark before a checked item.
        arrow: The mark after a line that opens a submenu.
        bar: A slider's filled and empty characters.
        slider_width: A slider's track, in cells.
        font: A monospaced font.
        fontsize: Points.
        padding: Cells between the border and the text.
    """

    foreground: str = "#33ff66"
    background: str = "#0b0f0b"
    dim: str = "#1f8a3f"
    highlight: str = "#33ff66"
    cursor: str = "block"
    border: str = "#33ff66"
    border_style: str = "single"
    check: str = "✓"
    arrow: str = "▸"
    bar: str = "█░"
    slider_width: int = 16

    def __post_init__(self) -> None:
        super().__post_init__()
        for option in (
            "foreground",
            "background",
            "dim",
            "highlight",
            "border",
        ):
            check_colour(self.name, option, getattr(self, option))
        check_choice(self.name, "cursor", self.cursor, CURSORS)
        check_choice(
            self.name, "border_style", self.border_style, BORDER_STYLES
        )
        if not isinstance(self.check, str) or not self.check:
            raise ValueError(f"{self.name}: check must be a mark like '✓'")
        if not isinstance(self.arrow, str) or not self.arrow:
            raise ValueError(f"{self.name}: arrow must be a mark like '▸'")
        if not isinstance(self.bar, str) or len(self.bar) != 2:
            raise ValueError(
                f"{self.name}: bar must be two characters, filled and "
                f"empty, like '█░': {self.bar!r}"
            )
        check_number(
            self.name, "slider_width", self.slider_width, 2, whole=True
        )

    def colour(self, option: str) -> RGBA:
        return check_colour(self.name, option, getattr(self, option))

    # -- the room an entry takes --------------------------------------------

    def border_cells(self) -> int:
        return 0 if self.border_style == "none" else 1

    def margin(self, cell_h: float) -> float:
        # with no border's line there, the text would touch the bar
        if self.border_cells() or not self.padding:
            return 0.0
        return float(round(cell_h / 2))

    def _lead(self, entries: Sequence[Entry]) -> int:
        """Cells before an entry's text: the cursor's, the check mark's."""
        arrow = 2 if self.cursor == "arrow" else 0
        mark = cells(self.check) + 1 if has_checks(entries) else 0
        return arrow + mark

    def _slider_cells(self) -> int:
        return self.slider_width + 2 + 5  # [track] 100%

    def entry_width(self, entry: Entry, entries: Sequence[Entry]) -> int:
        lead = self._lead(entries)
        if isinstance(entry, Item):
            return lead + cells(entry.title) + shortcut_cells(entry)
        if isinstance(entry, Submenu):
            return lead + cells(entry.title) + 1 + cells(self.arrow)
        if isinstance(entry, Slider):
            return lead + self._slider_cells()
        return 0

    def slider_track(
        self, col: int, width: int, entries: Sequence[Entry]
    ) -> tuple[int, int]:
        # after the lead (lined up with the items' text) and the "["
        return col + self._lead(entries) + 1, self.slider_width

    # -- drawing --------------------------------------------------------------

    def draw_frame(self, grid: Grid) -> None:
        grid.background(self.colour("background"))
        if self.border_style != "none":
            grid.box(
                0,
                0,
                grid.cols,
                grid.lines,
                BORDERS[self.border_style],
                self.colour("border"),
            )

    def _cursor(
        self, grid: Grid, line: int, col: int, selected: bool
    ) -> tuple[RGBA, int]:
        """Draw the cursor's part of a line.

        The text colour and the column the line's content starts at.
        """
        fg = self.colour("foreground")
        if self.cursor == "arrow":
            if selected:
                grid.text(line, col, ">", self.colour("highlight"))
            return (self.colour("highlight") if selected else fg), col + 2
        if selected and self.cursor == "block":
            b = self.border_cells()
            grid.fill(line, b, grid.cols - 2 * b, 1, self.colour("highlight"))
            return self.colour("background"), col
        if selected:  # underline
            return self.colour("highlight"), col
        return fg, col

    def draw_item(
        self,
        grid: Grid,
        line: int,
        col: int,
        width: int,
        item: Item,
        entries: Sequence[Entry],
        selected: bool,
    ) -> None:
        if item.action is None:  # a heading, over the items' text
            at = col + self._lead(entries)
            grid.text(line, at, item.title, self.colour("dim"))
            return
        fg = self._line(
            grid, line, col, item.title, item.checked, entries, selected
        )
        if item.shortcut:
            at = col + width - cells(item.shortcut)
            grid.text(line, at, item.shortcut, fg)

    def draw_submenu(
        self,
        grid: Grid,
        line: int,
        col: int,
        width: int,
        submenu: Submenu,
        entries: Sequence[Entry],
        selected: bool,
    ) -> None:
        fg = self._line(
            grid, line, col, submenu.title, False, entries, selected
        )
        grid.text(line, col + width - cells(self.arrow), self.arrow, fg)

    def _line(
        self,
        grid: Grid,
        line: int,
        col: int,
        title: str,
        checked: bool,
        entries: Sequence[Entry],
        selected: bool,
    ) -> RGBA:
        """A line with a title: the cursor, a check mark, the title.

        Returns the colour it was drawn in.
        """
        fg, at = self._cursor(grid, line, col, selected)
        if has_checks(entries):
            if checked:
                grid.text(line, at, self.check, fg)
            at += cells(self.check) + 1
        grid.text(line, at, title, fg)
        if selected and self.cursor == "underline":
            grid.underline(line, at, cells(title), fg)
        return fg

    def draw_separator(
        self, grid: Grid, line: int, col: int, width: int
    ) -> None:
        if self.border_style == "none":
            grid.text(line, col, "─" * width, self.colour("dim"))
            return
        chars = BORDERS[self.border_style]
        horiz, left, right = chars[4], chars[6], chars[7]
        grid.text(
            line,
            0,
            left + horiz * (grid.cols - 2) + right,
            self.colour("border"),
        )

    def draw_slider(
        self,
        grid: Grid,
        line: int,
        col: int,
        width: int,
        slider: Slider,
        value: float,
        entries: Sequence[Entry],
        selected: bool,
    ) -> None:
        fg, at = self._cursor(grid, line, col, selected)
        if has_checks(entries):  # line up with the items' text
            at += cells(self.check) + 1
        n = self.slider_width
        filled = round(value * n)
        full, empty = self.bar
        text = "[" + full * filled + empty * (n - filled) + "]"
        grid.text(line, at, text + f" {value:4.0%}", fg)


@dataclass(frozen=True)
class FlatStyle(TerminalStyle):
    """A plain list, like dmenu or rofi: no border, the selected line filled.

    Its options are `TerminalStyle`'s, with other defaults.

    Args:
        foreground: The text colour.
        background: The background colour.
        dim: The colour of headings.
        highlight: The colour of the selected line's cursor.
        cursor: How the selected line is shown: "block" (the line inverted),
            "arrow" (a `>` before it) or "underline".
        border: The border's colour.
        border_style: "single", "double", "rounded", "heavy", "ascii" or
            "none".
        check: The mark before a checked item.
        arrow: The mark after a line that opens a submenu.
        bar: A slider's filled and empty characters.
        slider_width: A slider's track, in cells.
        font: A monospaced font.
        fontsize: Points.
        padding: Cells between the border and the text.
    """

    foreground: str = "#c8c8d0"
    background: str = "#1f1f28"
    dim: str = "#6c6c7a"
    highlight: str = "#7e98e8"
    border: str = "#1f1f28"
    border_style: str = "none"
    check: str = "•"
    bar: str = "━─"
