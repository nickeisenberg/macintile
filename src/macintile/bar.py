"""The bar, like qtile's ``libqtile.bar``: a strip along the top of a
display, drawn by macintile, holding widgets.

    from macintile import bar, widget
    from macintile.config import Screen

    screens = [
        Screen(top=bar.Bar([widget.GroupBox(), widget.Clock()], 24)),
    ]

Where it goes (see ``barlayout.bar_geometry``): with the menu bar set to
hide, the bar takes the menu bar's place at the very top of each display;
with the menu bar showing, it sits just below it. On a display with a
camera notch and the menu bar hidden, the bar fills the strip beside the
notch (its height, not ``size``) and its widgets split around it at the
first ``Spacer``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile import color
from macintile.widget.base import Widget


class Bar:
    """``widgets`` left to right; ``size``: the height in points;
    ``background``: its colour (``"#rrggbb"``, ``"#rgb"`` or
    ``"#rrggbbaa"``)."""

    def __init__(
        self,
        widgets: Sequence[Widget],
        size: int = 24,
        *,
        background: str = "#000000",
    ) -> None:
        self.widgets = list(widgets)
        if not isinstance(size, (int, float)) or size <= 0:
            raise ValueError(f"Bar: size must be a positive number: {size!r}")
        self.size = size
        try:
            self.background = color.parse(background)
        except ValueError as e:
            raise ValueError(f"Bar: background: {e}") from None
        for w in self.widgets:
            if not isinstance(w, Widget):
                raise ValueError(f"Bar: not a widget: {w!r}")

    def configure(self, defaults: dict[str, Any]) -> None:
        """Give each widget the config's ``widget_defaults``."""
        for w in self.widgets:
            w.configure(defaults)

    def __repr__(self) -> str:
        return f"<Bar {len(self.widgets)} widgets, {self.size}pt>"
