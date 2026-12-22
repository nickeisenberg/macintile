"""The lines of a popup menu, free of macOS frameworks.

Widgets build a list of these and `wm.show_popup` shows it under the clicked
widget (`macintile.native.popup` and `macintile.native.popuppanel` draw it).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, TypeAlias

from macintile.lazy import LazyCall

if TYPE_CHECKING:
    from macintile.widget.base import Picture

log = logging.getLogger(__name__)

EMPTY = "(Empty)"  # the greyed line of a menu with nothing in it
ERROR = "(Error)"  # the greyed line of a menu whose lines couldn't be made


@dataclass(frozen=True)
class Item:
    """A line of the menu; picking it runs its action.

    Args:
        title: What the line says.
        action: What picking it runs: a function, or a lazy command
            (`lazy.spawn("...")`). None: a heading, shown greyed out.
        checked: Show a check mark before it.
        icon: A picture before its title (`Picture`, `AppIcon`, `FileIcon` or
            `Symbol`), drawn at the style's `icon_size`.
        shortcut: The hotkey that does the same, shown at the right:
            "\u2325\u21e7H". Only shown: a `Key` in the config makes it work.
    """

    title: str
    # a lazy command takes the window manager: `bind` gives it
    action: Callable[..., Any] | None = None
    checked: bool = False
    icon: Picture | None = None
    shortcut: str = ""


@dataclass(frozen=True)
class Slider:
    """A slider from 0 to 1.

    Args:
        value: Where it starts.
        on_change: Called with each value while it is dragged.
    """

    value: float
    on_change: Callable[[float], Any] = field(compare=False)


@dataclass(frozen=True)
class Separator:
    """A line between groups of lines."""

    pass


@dataclass(frozen=True)
class Submenu:
    """A line that opens another menu beside it.

    Args:
        title: What the line says.
        entries: The other menu's lines, or a function that returns them,
            called each time it opens (lines that change: recent files, open
            windows).
        icon: A picture before its title, as an `Item`'s.
    """

    title: str
    entries: Entries = field(default_factory=list)
    icon: Picture | None = None


Entry = Item | Slider | Separator | Submenu
Entries: TypeAlias = "Sequence[Entry] | Callable[[], Iterable[Entry]]"


def contents(entries: Entries) -> list[Entry]:
    """The lines a menu shows as it opens.

    Nothing to show is a greyed "(Empty)" line; a function that fails, or
    returns something other than lines, is logged and shows a greyed "(Error)"
    line, so one bad menu doesn't stop the others opening.

    Args:
        entries: The lines, or a function that returns them, called now.
    """
    if callable(entries):
        try:
            found = list(entries())
        except Exception:
            log.exception("a menu's lines could not be made")
            return [Item(ERROR)]
    else:
        found = list(entries)
    wrong = [e for e in found if not isinstance(e, Entry)]
    if wrong:
        log.error(
            "a menu's lines must be Item, Submenu, Separator or Slider, "
            "not %r",
            wrong[0],
        )
        return [Item(ERROR)]
    return [_checked_icon(e) for e in found] or [Item(EMPTY)]


def _checked_icon(entry: Entry) -> Entry:
    """`entry`, without its icon if that isn't a picture.

    Made by a function, so not checked as the config loaded: logged, and the
    line shown without one rather than failing to draw.
    """
    from macintile.widget.base import Picture  # (it imports this module)

    if (
        isinstance(entry, (Item, Submenu))
        and entry.icon is not None
        and not isinstance(entry.icon, Picture)
    ):
        log.error(
            "menu line %r: icon must be a Picture, AppIcon, FileIcon or "
            "Symbol, not %r",
            entry.title,
            entry.icon,
        )
        return dataclasses.replace(entry, icon=None)
    return entry


def given(entries: Entries, wm: Any) -> Entries:
    """`entries`, with the window manager given to lines that need it.

    `Windows()`, marked `needs_wm`.
    """
    if callable(entries) and getattr(entries, "needs_wm", False):
        return lambda: entries(wm)  # type: ignore[call-arg]
    return entries


def bind(entries: Sequence[Entry], wm: Any) -> list[Entry]:
    """`entries` with each lazy command run on `wm` when its line is picked.

    Also in submenus, bound as each opens.
    """
    out: list[Entry] = []
    for e in entries:
        if isinstance(e, Item) and isinstance(e.action, LazyCall):
            e = dataclasses.replace(e, action=_command(e.action, wm))
        elif isinstance(e, Submenu):
            inner = e.entries
            e = dataclasses.replace(
                e,
                entries=lambda inner=inner: bind(
                    contents(given(inner, wm)), wm
                ),
            )
        out.append(e)
    return out


def _command(command: LazyCall, wm: Any) -> Callable[[], None]:
    """A lazy command as a line's action.

    It runs on the window manager, then does what a command from a key does
    after (relayout, redraw the bars): a drawn menu runs it after its click is
    done.

    Args:
        command: The command.
        wm: The window manager.
    """

    def run() -> None:
        command(wm)
        wm.after_command()

    return run


def check_entries(owner: str, option: str, value: object) -> Entries:
    """A menu's lines as the config gives them, checked as it loads.

    A list of lines (its submenus' lists too) or a function returning them.
    """
    from macintile.widget.base import Picture  # (it imports this module)

    if callable(value):
        return value  # type: ignore[return-value]
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(
            f"{owner}: {option} must be a list of Item, Submenu, Separator "
            f"or Slider, or a function returning them, not {value!r}"
        )
    for e in value:
        if not isinstance(e, Entry):
            raise ValueError(
                f"{owner}: {option}: a line must be an Item, Submenu, "
                f"Separator or Slider, not {e!r}"
            )
        icon = e.icon if isinstance(e, (Item, Submenu)) else None
        if (
            isinstance(e, (Item, Submenu))
            and icon is not None
            and not isinstance(icon, Picture)
        ):
            raise ValueError(
                f"{owner}: {option}: {e.title!r}: icon must be a Picture, "
                f"AppIcon, FileIcon or Symbol, not {icon!r}"
            )
        if isinstance(e, Submenu):
            check_entries(owner, f"{option}: {e.title!r}", e.entries)
    return value
