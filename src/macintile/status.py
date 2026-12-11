"""The text of the menu bar indicator: ``1 [2] 3  │  (7) 8   columns``.

Per screen: the group it shows (``[2]`` on the focused screen, ``(7)`` on
the others) and the hidden groups that hold windows, under the screen they
belong on; then the focused screen's layout."""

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
        parts.append(" ".join(items))
    group = screens[current].group if 0 <= current < len(screens) else None
    layout = group.layout.name if group is not None else ""
    return "  │  ".join(parts) + f"   {layout}"
