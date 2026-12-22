"""A popup style drawn in points like an old desktop's menus.

`theme="mac"`: classic Mac OS, a white menu with a 1-point black border,
a hard black shadow, the selected line inverted and dotted separators.
`theme="win95"`: Windows 95, a grey menu with a raised bevel, the
selected line in navy and etched separators.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from macintile.canvas import Canvas
from macintile.color import RGBA
from macintile.geometry import Rect
from macintile.options import check_choice, check_colour, check_font
from macintile.popup import Entry, Item, Separator, Slider, Submenu
from macintile.popupstyle.base import (
    DrawnStyle,
    Layout,
    Measure,
    Row,
    State,
    has_checks,
)

THEMES: dict[str, dict[str, str]] = {
    "mac": {
        "font": "Geneva",
        "foreground": "#000000",
        "background": "#ffffff",
        "dim": "#808080",
        "highlight": "#000000",
        "highlight_text": "#ffffff",
        "border": "#000000",
        "light": "#ffffff",
        "dark": "#000000",
    },
    "win95": {
        "font": "Tahoma",
        "foreground": "#000000",
        "background": "#c0c0c0",
        "dim": "#808080",
        "highlight": "#000080",
        "highlight_text": "#ffffff",
        "border": "#404040",  # the bevel's outer dark edge
        "light": "#ffffff",
        "dark": "#808080",  # the bevel's inner dark edge
    },
}

SHADOW = 2.0  # points of the classic Mac menu's hard shadow
EDGE = 3.0  # points of frame (border, bevel) on each side
PAD_X = 14.0  # points left and right of a line's text
CHECK_W = 14.0  # points for the check mark, when an item has one
SLIDER_W = 150.0  # points of a slider's track
SEPARATOR_H = 8.0
SHORTCUT_GAP = 24.0  # points, at least, between a title and a shortcut
ARROW_W = 16.0  # points for a submenu's arrow, when a line has one
ICON_PAD = 4.0  # points left of a line's icon
ICON_GAP = 6.0  # points between a line's icon and its title
ICON_ROOM = 4.0  # points above and below an icon, in its line


@dataclass(frozen=True)
class RetroStyle(DrawnStyle):
    """Menus like an old desktop's: classic Mac OS or Windows 95.

    Each colour, and the font, defaults to the theme's; set one to change it.

    Example:
        `RetroStyle(theme="win95", icon_size=(32, 16))`

    Args:
        theme: "mac" (classic Mac OS) or "win95".
        font: The font. None: the theme's.
        fontsize: Points.
        foreground: The text colour. None: the theme's.
        background: The background colour. None: the theme's.
        dim: The colour of headings. None: the theme's.
        highlight: The selected line's colour. None: the theme's.
        highlight_text: The selected line's text colour. None: the theme's.
        border: The border's colour. None: the theme's.
        icon_size: Points square of a line's `icon`. Two numbers, `(32, 16)`,
            are for the menu itself and its submenus (Windows 95's Start
            menu: large icons, small ones in Programs). Lines line up whether
            or not they have an icon, and grow to fit it.
    """

    theme: str = "mac"
    font: str | None = None
    fontsize: float = 13
    foreground: str | None = None
    background: str | None = None
    dim: str | None = None
    highlight: str | None = None
    highlight_text: str | None = None
    border: str | None = None
    icon_size: float | tuple[float, float] = 16
    # how deep in submenus this copy draws (`at_depth`)
    depth: int = field(default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        name = type(self).__name__
        check_choice(name, "theme", self.theme, tuple(THEMES))
        check_font(name, self.font, self.fontsize)
        sizes = (
            self.icon_size
            if isinstance(self.icon_size, tuple)
            else (self.icon_size,)
        )
        if not 1 <= len(sizes) <= 2 or not all(
            isinstance(v, (int, float))
            and not isinstance(v, bool)
            and math.isfinite(v)
            and v > 0
            for v in sizes
        ):
            raise ValueError(
                f"{name}: icon_size must be a positive number, or two "
                f"(the menu's, its submenus'): {self.icon_size!r}"
            )
        for option in (
            "foreground",
            "background",
            "dim",
            "highlight",
            "highlight_text",
            "border",
        ):
            value = getattr(self, option)
            if value is not None:
                check_colour(name, option, value)

    def colour(self, option: str) -> RGBA:
        value = getattr(self, option, None) or THEMES[self.theme][option]
        return check_colour(type(self).__name__, option, value)

    def at_depth(self, depth: int) -> RetroStyle:
        return self.replace(depth=depth)

    @property
    def side(self) -> float:
        """Points square of an icon at this depth."""
        if isinstance(self.icon_size, tuple):
            top, deeper = (*self.icon_size, self.icon_size[-1])[:2]
            return float(top if self.depth == 0 else deeper)
        return float(self.icon_size)

    @property
    def face(self) -> str | None:
        return self.font or THEMES[self.theme]["font"]

    @property
    def shadow(self) -> float:
        return SHADOW if self.theme == "mac" else 0.0

    # -- layout ---------------------------------------------------------------

    def layout(self, entries: Sequence[Entry], measure: Measure) -> Layout:
        line_h = measure("Mg", self.face, self.fontsize)[1]
        item_h = round(line_h + 4)
        lead = CHECK_W if has_checks(entries) else 0.0
        icons = any(getattr(e, "icon", None) is not None for e in entries)
        icon = self.side if icons else 0.0
        if icons:  # the icon's column, then the title
            item_h = max(item_h, round(icon + 2 * ICON_ROOM))
            title_x = lead + ICON_PAD + icon + ICON_GAP
        else:
            title_x = lead + PAD_X
        text_w = 0.0
        has_sub = any(isinstance(e, Submenu) for e in entries)
        arrow = ARROW_W if has_sub else 0.0
        shortcuts: dict[str, float] = {}  # their widths
        for e in entries:
            if isinstance(e, (Item, Submenu)):
                line_w = measure(e.title, self.face, self.fontsize)[0]
                if isinstance(e, Item) and e.shortcut:
                    s_w = measure(e.shortcut, self.face, self.fontsize)[0]
                    shortcuts[e.shortcut] = s_w
                    line_w += SHORTCUT_GAP + s_w
                text_w = max(text_w, line_w)
            elif isinstance(e, Slider):
                text_w = max(text_w, SLIDER_W)
        inner_w = title_x + text_w + arrow + PAD_X
        w = inner_w + 2 * EDGE
        y = EDGE
        rows = []
        for i, e in enumerate(entries):
            h = SEPARATOR_H if isinstance(e, Separator) else item_h
            if isinstance(e, Slider):
                h = item_h + 6
            rect = Rect(EDGE, y, inner_w, h)
            track = None
            if isinstance(e, Slider):
                track = Rect(EDGE + title_x, y, SLIDER_W, h)
            rows.append(Row(i, rect, track))
            y += h
        h = y + EDGE
        return Layout(
            w + self.shadow,
            h + self.shadow,
            tuple(rows),
            (w, h, lead, line_h, icon, title_x, shortcuts),
        )

    # -- drawing --------------------------------------------------------------

    def draw(
        self,
        canvas: Canvas,
        entries: Sequence[Entry],
        layout: Layout,
        state: State,
    ) -> None:
        w, h, lead, line_h, icon, title_x, shortcuts = layout.data
        self._frame(canvas, w, h)
        for row in layout.rows:
            entry = entries[row.index]
            selected = state.selected == row.index
            if isinstance(entry, Separator):
                self._separator(canvas, row.rect)
            elif isinstance(entry, Slider):
                self._slider(
                    canvas, row, state.value(entries, row.index), selected
                )
            elif isinstance(entry, Item):
                fg = self._item(
                    canvas,
                    row.rect,
                    entry,
                    lead,
                    line_h,
                    icon,
                    title_x,
                    selected,
                )
                if entry.shortcut:
                    r = row.rect
                    canvas.text(
                        r.right - PAD_X - shortcuts[entry.shortcut],
                        r.y + (r.h - line_h) / 2,
                        entry.shortcut,
                        fg,
                        self.face,
                        self.fontsize,
                    )
            elif isinstance(entry, Submenu):
                line = Item(entry.title, _opens, icon=entry.icon)  # as an item
                fg = self._item(
                    canvas,
                    row.rect,
                    line,
                    lead,
                    line_h,
                    icon,
                    title_x,
                    selected,
                )
                r = row.rect
                mark = "▸" if self.theme == "mac" else "▶"
                y = r.y + (r.h - line_h) / 2
                canvas.text(
                    r.right - PAD_X - 4, y, mark, fg, self.face, self.fontsize
                )

    def _frame(self, c: Canvas, w: float, h: float) -> None:
        if self.theme == "mac":
            c.rect(SHADOW, SHADOW, w, h, self.colour("border"))  # shadow
            c.rect(0, 0, w, h, self.colour("background"))
            c.frame(0, 0, w, h, self.colour("border"))
            return
        # win95: a raised bevel, two lines deep
        c.rect(0, 0, w, h, self.colour("background"))
        self._bevel(
            c,
            Rect(0, 0, w, h),
            self.colour("background"),
            self.colour("border"),
        )
        self._bevel(
            c,
            Rect(1, 1, w - 2, h - 2),
            self.colour("light"),
            self.colour("dark"),
        )

    @staticmethod
    def _bevel(c: Canvas, r: Rect, light: RGBA, dark: RGBA) -> None:
        """Lines along a rectangle's inside edges.

        Args:
            c: The canvas.
            r: The rectangle.
            light: The top and left lines' colour.
            dark: The bottom and right lines' colour.
        """
        x0, y0 = r.x + 0.5, r.y + 0.5
        x1, y1 = r.right - 0.5, r.bottom - 0.5
        c.line(x0, y0, x1, y0, light)
        c.line(x0, y0, x0, y1, light)
        c.line(x0, y1, x1, y1, dark)
        c.line(x1, y0, x1, y1, dark)

    def _item(
        self,
        c: Canvas,
        r: Rect,
        item: Item,
        lead: float,
        line_h: float,
        icon: float,
        title_x: float,
        selected: bool,
    ) -> RGBA:
        """Draw an item's line.

        Args:
            c: The canvas.
            r: The line.
            item: The item.
            lead: Points before the icon's column: room for a check mark.
            line_h: The text's height.
            icon: The icon's column, in points wide. 0: no icons.
            title_x: Where its title starts, from the line's left.
            selected: Whether it is selected.

        Returns:
            The colour of its text.
        """
        if item.action is None:
            fg = self.colour("dim")
        elif selected:
            c.rect(r.x, r.y, r.w, r.h, self.colour("highlight"))
            fg = self.colour("highlight_text")
        else:
            fg = self.colour("foreground")
        y = r.y + (r.h - line_h) / 2
        if item.checked:
            c.text(r.x + 4, y, "✓", fg, self.face, self.fontsize)
        if item.icon is not None and icon > 0:
            picture = item.icon.icon(icon)
            if picture.size > icon:  # its own size, within the column
                picture = picture._replace(size=icon)
            if item.action is None:  # greyed, as its title
                picture = picture._replace(alpha=picture.alpha * 0.5)
            side = picture.size
            c.image(
                picture,
                r.x + lead + ICON_PAD + (icon - side) / 2,
                r.y + (r.h - side) / 2,
            )
        c.text(r.x + title_x, y, item.title, fg, self.face, self.fontsize)
        return fg

    def _separator(self, c: Canvas, r: Rect) -> None:
        y = r.y + r.h / 2
        if self.theme == "mac":
            x = r.x
            while x < r.right:  # dotted
                c.rect(x, y, 1, 1, self.colour("dim"))
                x += 2
            return
        # win95: etched, a dark line over a light one
        c.line(r.x + 2, y - 0.5, r.right - 2, y - 0.5, self.colour("dark"))
        c.line(r.x + 2, y + 0.5, r.right - 2, y + 0.5, self.colour("light"))

    def _slider(
        self, c: Canvas, row: Row, value: float, selected: bool
    ) -> None:
        assert row.track is not None
        t = row.track
        track = Rect(t.x, t.y + t.h / 2 - 5, t.w, 10)
        fill = self.colour("highlight")
        if self.theme == "mac":
            c.rect(
                track.x, track.y, track.w, track.h, self.colour("background")
            )
            c.rect(track.x, track.y, track.w * value, track.h, fill)
            c.frame(
                track.x,
                track.y,
                track.w,
                track.h,
                self.colour("border"),
                2 if selected else 1,
            )
            return
        # win95: a sunken well, filled in navy
        c.rect(track.x, track.y, track.w, track.h, self.colour("light"))
        c.rect(track.x, track.y, track.w * value, track.h, fill)
        self._bevel(c, track, self.colour("dark"), self.colour("light"))
        if selected:
            c.frame(
                track.x - 2,
                track.y - 2,
                track.w + 4,
                track.h + 4,
                self.colour("foreground"),
            )


def _opens() -> None:
    """The action of a submenu's line drawn as an item.

    Never run (the panel opens the submenu).
    """
