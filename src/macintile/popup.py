"""What a widget's popup menu holds, free of macOS frameworks: widgets
build a list of these and ``wm.show_popup`` shows it under the clicked
widget (``macintile.native.popup`` draws it)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Item:
    """A line of the menu; picking it runs ``action``. Without an action
    it is a heading, shown greyed out."""

    title: str
    action: Callable[[], Any] | None = None
    checked: bool = False


@dataclass(frozen=True)
class Slider:
    """A slider from 0 to 1; ``on_change`` gets each value while it is
    dragged."""

    value: float
    on_change: Callable[[float], Any] = field(compare=False)


@dataclass(frozen=True)
class Separator:
    pass


@dataclass(frozen=True)
class Submenu:
    """A line that opens another menu, ``entries``, beside it."""

    title: str
    entries: list[Entry] = field(default_factory=list)


Entry = Item | Slider | Separator | Submenu
