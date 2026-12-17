"""Battery: the battery's charge, like qtile's."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.popup import Entry, Item, Separator
from macintile.widget.base import (
    Context,
    Piece,
    Widget,
    check_format,
    colour_option,
    icons_option,
    level_icon,
)

# What reads the battery: ``macintile.native.battery``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None


def use_backend(backend: Any) -> None:
    global _backend
    _backend = backend


class Battery(Widget):
    """The battery, every ``update_interval`` seconds.

    ``format``: ``{char}`` (``charge_char`` while charging,
    ``discharge_char`` on battery, ``full_char`` when full on power,
    ``not_charging_char`` on power but not charging), ``{percent}`` the
    charge as 0..1 (``{percent:2.0%}`` shows "80%"), ``{hour}`` and
    ``{min}`` the time to empty (to full while charging; 0:00 when macOS
    doesn't know yet), ``{icon}`` the one of ``icons`` for the charge
    (the charge cut into as many equal slices as there are icons, the
    emptiest first; "" without ``icons``). Below ``low_percentage`` on
    battery, it is drawn in
    ``low_foreground``. Shows nothing on a Mac without a battery. A click
    opens a menu under it: the charge, the power source, the time left,
    and the Battery settings."""

    def __init__(
        self,
        *,
        format: str = "{char} {percent:2.0%}",
        charge_char: str = "^",
        discharge_char: str = "V",
        full_char: str = "=",
        not_charging_char: str = "*",
        icons: Sequence[str] = (),
        low_percentage: float = 0.1,
        low_foreground: str = "#ff0000",
        update_interval: float = 30.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.format = check_format(
            "Battery",
            "format",
            format,
            char="^",
            percent=0.5,
            hour=1,
            min=5,
            icon="x",
        )
        self.icons = icons_option("Battery", "icons", icons)
        self.charge_char = charge_char
        self.discharge_char = discharge_char
        self.full_char = full_char
        self.not_charging_char = not_charging_char
        self.low_percentage = low_percentage
        self.low_foreground = colour_option(
            "Battery", "low_foreground", low_foreground
        )
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = _backend.status() if _backend is not None else None

    def _char(self, s: Any) -> str:
        if s.charging:
            return self.charge_char
        if not s.on_power:
            return self.discharge_char
        return self.full_char if s.charged else self.not_charging_char

    def pieces(self, ctx: Context) -> list[Piece]:
        s = self._status
        if s is None:
            return []
        minutes = max(0, s.minutes)
        text = self.format.format(
            char=self._char(s),
            percent=s.percent,
            icon=level_icon(self.icons, s.percent),
            hour=minutes // 60,
            min=minutes % 60,
        )
        low = not s.on_power and s.percent < self.low_percentage
        return [Piece(text, self.low_foreground if low else None)]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.show_popup(self.menu(ctx.wm), self.popup)

    def menu(self, wm: Any) -> list[Entry]:
        s = _backend.status() if _backend is not None else None
        entries: list[Entry] = []
        if s is not None:
            source = "Power Adapter" if s.on_power else "Battery"
            entries += [
                Item(f"Battery: {s.percent:.0%}"),
                Item(f"Power Source: {source}"),
                Item(_state(s)),
                Separator(),
            ]
        entries.append(
            Item("Battery Settings…", lambda: wm.open_settings("battery"))
        )
        return entries


def _state(s: Any) -> str:
    """What the battery is doing, with the time it takes when known."""
    known = s.minutes > 0
    left = f"{s.minutes // 60}:{s.minutes % 60:02d}"
    if s.charging:
        return f"Charging: {left} until full" if known else "Charging"
    if s.on_power:
        return "Fully Charged" if s.charged else "Not Charging"
    return f"{left} remaining" if known else "Estimating time remaining"
