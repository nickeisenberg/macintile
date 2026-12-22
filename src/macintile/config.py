"""User-facing config objects, named like qtile's `libqtile.config`."""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from macintile import color, paths
from macintile.bar.config import POSITIONS, Bar
from macintile.options import check_choice

log = logging.getLogger(__name__)

WALLPAPER_MODES = ("fill", "fit", "stretch", "center")


class Key:
    """A hotkey, which the focused app never sees.

    Example:
        `Key(["mod1", "control"], "h", lazy.layout.left())`

    Args:
        modifiers: Any of `mod1` (also `alt`, `option`), `mod4` (`cmd`,
            `super`), `control` (`ctrl`) and `shift`.
        key: The key: a letter, a digit, `Return`, `Tab`, `space`, ...
        *commands: What it runs: lazy commands, or functions given the window
            manager.
        desc: What it does, for a list of the keys.
    """

    def __init__(
        self,
        modifiers: Sequence[str],
        key: str,
        *commands: Callable[[Any], Any],
        desc: str = "",
    ) -> None:
        self.modifiers = list(modifiers)
        self.key = key
        self.commands = commands
        self.desc = desc

    def __repr__(self) -> str:
        return f"<Key {'+'.join([*self.modifiers, self.key])}>"


@dataclass
class Group:
    """A workspace, as qtile's `Group`.

    Args:
        name: Its name, which commands use: `lazy.group["3"]`.
        label: What the bar and the indicator show. None: the name.
        screen_affinity: The display it belongs on: 0 is the main one. None:
            any.
        layout: The name of the layout it starts in, e.g. `"monadtall"`.
            None: the first in `layouts`.
        matches: New windows matching any of these open in this group.
    """

    name: str
    label: str | None = None
    screen_affinity: int | None = None
    layout: str | None = None  # name of the initial layout, e.g. "columns"
    matches: list[Match] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.name = str(self.name)
        if self.label is None:
            self.label = self.name


@dataclass
class Match:
    """Matches windows, e.g. for `float_rules`.

    All the fields given must match. Strings match exactly; compiled regexes
    with `search`.

    Args:
        app: The app's name, e.g. "Calculator".
        bundle_id: The app's bundle id, e.g. "com.apple.calculator".
        title: The window's title.
        func: Called with the window; True matches. One that raises doesn't
            match, and the error is logged once.
        center: In `float_rules`, a new window this rule floats is centred on
            its screen, keeping its own size. Not used for matching.
    """

    app: str | re.Pattern[str] | None = None
    bundle_id: str | re.Pattern[str] | None = None
    title: str | re.Pattern[str] | None = None
    func: Callable[[Any], bool] | None = field(default=None, repr=False)
    center: bool = False
    _func_failed: bool = field(
        default=False, init=False, repr=False, compare=False
    )

    @staticmethod
    def _cmp(pattern: str | re.Pattern[str] | None, value: str | None) -> bool:
        if pattern is None:
            return True
        if value is None:
            return False
        if isinstance(pattern, re.Pattern):
            return pattern.search(value) is not None
        return pattern == value

    def compare(self, win: Any) -> bool:
        """`win` has `app_name`, `bundle_id` and `title`."""
        return (
            self._cmp(self.app, win.app_name)
            and self._cmp(self.bundle_id, win.bundle_id)
            and self._cmp(self.title, win.title)
            and (self.func is None or self._call_func(win))
        )

    def _call_func(self, win: Any) -> bool:
        assert self.func is not None
        try:
            return bool(self.func(win))
        except Exception:
            if not self._func_failed:  # once: it is asked about every window
                self._func_failed = True
                log.exception("%r: func raised; taken as no match", self)
            return False


class Screen:
    """A display's bars and wallpaper, like qtile's `Screen`.

    `screens[0]` in the config is the main display, the others follow left
    to right. Displays without an entry get no bar.

    Args:
        top: The bar at its top. None: none.
        bottom: The bar at its bottom. None: none.
        wallpaper: A picture for the display's desktop, set as the config
            loads. `~` is expanded; a relative path is from the config's
            folder. None: left as it is.
        wallpaper_mode: How it fills the display, as System Settings offers:
            "fill" (cropped to cover it), "fit", "stretch" or "center".
    """

    def __init__(
        self,
        top: Bar | None = None,
        bottom: Bar | None = None,
        wallpaper: str | None = None,
        wallpaper_mode: str = "fill",
    ) -> None:
        for name, bar in (("top", top), ("bottom", bottom)):
            if bar is not None and not isinstance(bar, Bar):
                raise ValueError(f"Screen: {name} is not a Bar: {bar!r}")
        self.top = top
        self.bottom = bottom
        if wallpaper is not None:
            if not isinstance(wallpaper, (str, os.PathLike)):
                raise ValueError(
                    f"Screen: wallpaper must be a path: {wallpaper!r}"
                )
            wallpaper = paths.resolve(wallpaper)
        self.wallpaper = wallpaper
        check_choice(
            "Screen", "wallpaper_mode", wallpaper_mode, WALLPAPER_MODES
        )
        self.wallpaper_mode = wallpaper_mode

    @property
    def bars(self) -> dict[str, Bar]:
        """Its bars, by position ("top", "bottom")."""
        return {p: b for p in POSITIONS if (b := getattr(self, p)) is not None}

    def __repr__(self) -> str:
        return f"<Screen top={self.top!r} bottom={self.bottom!r}>"


class ScreenIndicator:
    """How the menu bar indicator shows each screen's groups and layout.

    `1 (2) 3 4 5 6  columns` by default. Set `screen_indicator = None` in the
    config for no indicator. Colours are `"#rrggbb"`, `"#rgb"` or
    `"#rrggbbaa"`.

    Args:
        current: The group on the screen; `{}` is its label.
        focused: The group on the focused screen, with more than one display.
        other: The other groups.
        separator: Between groups.
        hide_empty: Leave out groups with no windows; never the one on the
            screen.
        show_layout: Show the screen's layout name.
        layout_format: How the layout name is shown; `{}` is the name.
        active: The colour of groups with windows.
        inactive: The colour of groups without windows.
        layout_color: The colour of the layout name.
        focused_color: The colour of the focused screen's group, with one
            display too. None: as the other groups.
    """

    def __init__(
        self,
        *,
        current: str = "({})",
        focused: str = "[{}]",
        other: str = "{}",
        separator: str = " ",
        hide_empty: bool = False,
        show_layout: bool = True,
        layout_format: str = "  {}",
        active: str = "#000000",
        inactive: str = "#ffffff",
        layout_color: str = "#ffffff",
        focused_color: str | None = None,
    ) -> None:
        for name, fmt in (
            ("current", current),
            ("focused", focused),
            ("other", other),
            ("layout_format", layout_format),
        ):
            try:
                fmt.format("x")
            except (IndexError, KeyError, ValueError, AttributeError) as e:
                raise ValueError(
                    f"ScreenIndicator: bad {name} {fmt!r}: {e}"
                ) from None
        self.current = current
        self.focused = focused
        self.other = other
        self.separator = separator
        self.hide_empty = hide_empty
        self.show_layout = show_layout
        self.layout_format = layout_format
        self.active = _colour("active", active)
        self.inactive = _colour("inactive", inactive)
        self.layout_color = _colour("layout_color", layout_color)
        self.focused_color = (
            None
            if focused_color is None
            else _colour("focused_color", focused_color)
        )

    def __repr__(self) -> str:
        return f"<ScreenIndicator current={self.current!r}>"


def _colour(name: str, value: object) -> color.RGBA:
    if not isinstance(value, str):
        raise ValueError(
            f'ScreenIndicator: {name} must be a colour like "#ff8800", '
            f"not {value!r}"
        )
    return color.parse(value)
