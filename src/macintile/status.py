"""What the menu bar indicator shows.

Per screen: every group that belongs there (shown on it, or hidden and
pinned to it), the one it shows marked, then that group's layout:
`1 (2) 3 4 5 6  columns` by default. A group that holds windows is
drawn in one colour, an empty one in another. The format and colours come
from the config's `ScreenIndicator`.

When every display has its own menu bar, each one shows only its own
screen's part. Otherwise the one menu bar shows them all, joined:
`1 (2) 3 4 5 6  columns  │  (7) 8 9 10  floating`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from macintile.color import RGBA
from macintile.config import ScreenIndicator
from macintile.group import Group
from macintile.screen import Screen, affine_screen

DEFAULT = ScreenIndicator()


class Segment(NamedTuple):
    """A piece of the screen indicator's text, in its colour."""

    text: str
    color: RGBA


def text_of(segments: Sequence[Segment]) -> str:
    """The segments' text, without colours."""
    return "".join(s.text for s in segments)


def screen_status(
    screen: Screen,
    screens: Sequence[Screen],
    groups: Sequence[Group],
    ind: ScreenIndicator = DEFAULT,
    focused: Screen | None = None,
) -> list[Segment]:
    """The indicator's text for `screen`, as coloured segments.

    Args:
        screen: The screen it is for.
        screens: Every screen.
        groups: Every group.
        ind: How it looks.
        focused: The screen with focus; its group is drawn in
            `ind.focused_color`, and with more than one screen as
            `ind.focused`.
    """
    is_focused = screen is focused
    out: list[Segment] = []
    for g in groups:
        home = affine_screen(g, screens) or screens[0]
        color = ind.active if g.windows else ind.inactive
        if g.screen is screen and is_focused and len(screens) > 1:
            label = ind.focused.format(g.label)
            color = ind.focused_color or color
        elif g.screen is screen:
            label = ind.current.format(g.label)
            if is_focused:
                color = ind.focused_color or color
        elif g.screen is None and home is screen:
            if ind.hide_empty and not g.windows:
                continue
            label = ind.other.format(g.label)
        else:
            continue
        if out:
            out.append(Segment(ind.separator, ind.inactive))
        out.append(Segment(label, color))
    if ind.show_layout and screen.group is not None:
        out.append(
            Segment(
                ind.layout_format.format(screen.group.layout.name),
                ind.layout_color,
            )
        )
    return out


def format_status(
    screens: Sequence[Screen],
    groups: Sequence[Group],
    ind: ScreenIndicator = DEFAULT,
    focused: Screen | None = None,
) -> list[Segment]:
    """Every screen's indicator text, side by side, `│` between them."""
    out: list[Segment] = []
    for s in screens:
        if out:
            out.append(Segment("  │  ", ind.inactive))
        out += screen_status(s, screens, groups, ind, focused)
    return out
