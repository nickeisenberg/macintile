"""The text of the menu bar indicator:
``1 [2] 3 columns  │  (7) 8 floating``.

Per screen: the group it shows (``[2]`` on the focused screen, ``(7)`` on
the others), the hidden groups that hold windows, under the screen they
belong on, and the layout of the group it shows. macOS draws the same
status item in every display's menu bar, so each screen's layout is named
in its own part rather than only the focused one's."""

from __future__ import annotations

from collections.abc import Sequence

from macintile.group import Group
from macintile.screen import Screen, affine_screen


def format_status(
    screens: Sequence[Screen], groups: Sequence[Group], current: int
) -> str:
    parts = []
    for s in screens:
        items = []
        for g in groups:
            home = affine_screen(g, screens) or screens[0]
            if g.screen is s:
                items.append(
                    f"[{g.label}]" if s.index == current else f"({g.label})"
                )
            elif g.screen is None and g.windows and home is s:
                items.append(g.label)
        if s.group is not None:
            items.append(s.group.layout.name)
        parts.append(" ".join(items))
    return "  │  ".join(parts)
