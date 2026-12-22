"""Which windows macintile manages, and whether they tile or float."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Literal

from macintile.config import Match

Kind = Literal["tile", "float"]

# AX roles and subroles (plain strings, so this module needs no pyobjc).
WINDOW_ROLE = "AXWindow"
STANDARD_WINDOW = "AXStandardWindow"
FLOATING_SUBROLES = {"AXDialog", "AXFloatingWindow", "AXSystemDialog"}


def classify(win: Any, float_rules: Iterable[Match]) -> Kind | None:
    """Whether a window tiles, floats, or is left alone.

    Args:
        win: The window: its `role`, `subrole`, `minimized`, `fullscreen`,
            `resizable` and what `Match.compare` reads.
        float_rules: The config's `float_rules`.

    Returns:
        `"tile"`, `"float"`, or None to leave the window alone.
    """
    if win.role != WINDOW_ROLE or win.minimized or win.fullscreen:
        return None
    subrole = win.subrole
    if subrole == STANDARD_WINDOW:
        if any(rule.compare(win) for rule in float_rules):
            return "float"
        return "tile" if win.resizable else "float"
    if subrole in FLOATING_SUBROLES:
        return "float"
    return None


def wants_center(win: Any, float_rules: Iterable[Match]) -> bool:
    """True if a float rule with `center=True` matches `win`."""
    return any(rule.center and rule.compare(win) for rule in float_rules)
