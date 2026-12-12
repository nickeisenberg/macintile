"""What the menu bar indicator shows.

Per screen: every group that belongs there (shown on it, or hidden and
pinned to it), the one it shows in parentheses, then that group's layout:
``1 (2) 3 4 5 6  columns``. A group that holds windows is drawn dark, an
empty one light (see ``Segment``).

When every display has its own menu bar, each one shows only its own
screen's part. Otherwise the one menu bar shows them all, joined:
``1 (2) 3 4 5 6  columns  │  (7) 8 9 10  floating``."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from macintile.group import Group
from macintile.screen import Screen, affine_screen


class Segment(NamedTuple):
    text: str
    # a group: holding windows (True, drawn dark) or empty (False, drawn
    # light); None for the rest (layout, spaces), drawn in the label colour
    occupied: bool | None = None


def text_of(segments: Sequence[Segment]) -> str:
    return "".join(s.text for s in segments)


def screen_status(
    screen: Screen, screens: Sequence[Screen], groups: Sequence[Group]
) -> list[Segment]:
    out: list[Segment] = []
    for g in groups:
        home = affine_screen(g, screens) or screens[0]
        if g.screen is screen:
            label = f"({g.label})"
        elif g.screen is None and home is screen:
            label = g.label
        else:
            continue
        if out:
            out.append(Segment(" "))
        out.append(Segment(label, bool(g.windows)))
    if screen.group is not None:
        out.append(Segment(f"  {screen.group.layout.name}"))
    return out


def format_status(
    screens: Sequence[Screen], groups: Sequence[Group]
) -> list[Segment]:
    out: list[Segment] = []
    for s in screens:
        if out:
            out.append(Segment("  │  "))
        out += screen_status(s, screens, groups)
    return out
