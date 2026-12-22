"""The bar, like qtile's `libqtile.bar`.

A strip along the top or the bottom of a display, drawn by macintile, holding
widgets.

    from macintile import bar, widget
    from macintile.config import Screen

    screens = [
        Screen(top=bar.Bar([widget.GroupBox(), widget.Clock()], 24)),
    ]

Where it goes (see `bar.layout.bar_geometry`): with the menu bar set to
hide, the bar takes the menu bar's place at the very top of each display;
with the menu bar showing, it sits just below it. On a display with a
camera notch and the menu bar hidden, the bar fills the strip beside the
notch (its height, not `size`) and its widgets split around it at the
first `Spacer`. A bottom bar (`Screen(bottom=...)`) sits on the
display's usable bottom edge, above the Dock.

With a `margin`, the bar floats: it keeps that many points from the
display's edges (and the notch), and windows tile below it and its
margin. `radius` rounds its corners, `border` and `border_width`
outline it. Beside a notch, it is two pieces, one each side.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.options import check_colour, check_number, optional_colour
from macintile.widget.base import Widget

POSITIONS = ("top", "bottom")  # where a Screen's bars go


class Bar:
    """A bar of widgets, like qtile's `Bar`.

    Example:
        `bar.Bar([widget.GroupBox(), widget.Spacer(), widget.Clock()], 24)`

    Args:
        widgets: The widgets, left to right.
        size: The height in points.
        background: Its colour: `"#rrggbb"`, `"#rgb"` or `"#rrggbbaa"`.
        margin: Points it floats off the display's edges.
        radius: How round its corners are, in points.
        border: The colour of its outline. None: none.
        border_width: Its outline's width in points. None: 1 with a `border`.
    """

    def __init__(
        self,
        widgets: Sequence[Widget],
        size: int = 24,
        *,
        background: str = "#000000",
        margin: float = 0,
        radius: float = 0,
        border: str | None = None,
        border_width: float | None = None,
    ) -> None:
        self.widgets = list(widgets)
        if not isinstance(size, (int, float)) or size <= 0:
            raise ValueError(f"Bar: size must be a positive number: {size!r}")
        self.size = size
        self.background = check_colour("Bar", "background", background)
        if border_width is None:  # a border alone: a 1pt outline
            border_width = 1 if border is not None else 0
        for option, value in (
            ("margin", margin),
            ("radius", radius),
            ("border_width", border_width),
        ):
            check_number("Bar", option, value)
        self.margin = float(margin)
        self.radius = float(radius)
        self.border = optional_colour("Bar", "border", border)
        self.border_width = float(border_width)
        for w in self.widgets:
            if not isinstance(w, Widget):
                raise ValueError(f"Bar: not a widget: {w!r}")

    def configure(self, defaults: dict[str, Any]) -> None:
        """Give each widget the config's `widget_defaults`."""
        for w in self.widgets:
            w.configure(defaults)

    @property
    def shaped(self) -> bool:
        """Floating, rounded or outlined.

        Drawn as pieces, not filling its window.
        """
        return bool(self.margin or self.radius or self.border_width)

    def __repr__(self) -> str:
        return f"<Bar {len(self.widgets)} widgets, {self.size}pt>"
