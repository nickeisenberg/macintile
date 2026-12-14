"""Battery: the battery's charge, like qtile's."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import (
    CONTROL_CENTER,
    Context,
    Piece,
    Widget,
    check_format,
    colour_option,
)

# What reads the battery: ``macintile.native.battery``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None

# the system's battery menu: Control Center's icon in the menu bar
BATTERY_ITEM = "com.apple.menuextra.battery"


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
    doesn't know yet). Below ``low_percentage`` on battery, it is drawn in
    ``low_foreground``. Shows nothing on a Mac without a battery. A click
    opens the system's battery menu under it, as the battery icon in the
    menu bar does (with that icon turned on in Control Center's
    settings)."""

    def __init__(
        self,
        *,
        format: str = "{char} {percent:2.0%}",
        charge_char: str = "^",
        discharge_char: str = "V",
        full_char: str = "=",
        not_charging_char: str = "*",
        low_percentage: float = 0.1,
        low_foreground: str = "#ff0000",
        update_interval: float = 30.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.format = check_format(
            "Battery", "format", format, char="^", percent=0.5, hour=1, min=5
        )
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
            hour=minutes // 60,
            min=minutes % 60,
        )
        low = not s.on_power and s.percent < self.low_percentage
        return [Piece(text, self.low_foreground if low else None)]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_menu_bar_item(CONTROL_CENTER, BATTERY_ITEM)
