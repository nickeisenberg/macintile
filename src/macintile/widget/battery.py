"""Battery: the battery's charge, like qtile's."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.options import check_number
from macintile.popup import Entry, Item, Separator
from macintile.widget.base import (
    Context,
    Label,
    Piece,
    Widget,
    check_format,
    check_labels_format,
    default_size,
    format_pieces,
    label_option,
    labels_option,
    level,
    thresholds_option,
)

# What reads the battery: ``macintile.native.battery``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None


def use_backend(backend: Any) -> None:
    """Set where the widget reads its state from.

    The bar sets the macOS one; the widget module itself imports no AppKit, so
    tests can pass a fake.
    """
    global _backend
    _backend = backend


class Battery(Widget):
    """The battery's charge and state.

    Shows nothing on a Mac without a battery. A click opens a menu under it:
    the charge, the power source, the time left, and the Battery settings.

    Args:
        format: What it shows. Its fields:

            - `{char}`: what the battery is doing, one of the four `*_char`
              options.
            - `{icon}`: how full it is: the one of `icons` for the charge;
              "" without `icons`.
            - `{percent}`: the charge as 0..1; `{percent:2.0%}` shows "80%".
            - `{hour}`, `{min}`: the time to empty, or to full while
              charging; 0:00 when macOS doesn't know yet.
        charge_char: `{char}` while charging.
        discharge_char: `{char}` on battery.
        full_char: `{char}` when full, on power.
        not_charging_char: `{char}` on power but not charging (held, e.g. at
            80%).
        icons: `{icon}` by the charge, lowest first. Each `*_char` and each of
            `icons` is a `Label`: a string, a `Text` or a `Picture`, drawn
            where its field is.
        thresholds: Where each of `icons` but the first starts, 0..1: `[0.1]`
            with two icons shows the first below 10%. None: equal slices.
        update_interval: Seconds between updates.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        *,
        format: str = "{char} {percent:2.0%}",
        charge_char: Label = "^",
        discharge_char: Label = "V",
        full_char: Label = "=",
        not_charging_char: Label = "*",
        icons: Sequence[Label] = (),
        thresholds: Sequence[float] | None = None,
        update_interval: float = 30.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        name = "Battery"
        self.charge_char = label_option(name, "charge_char", charge_char)
        self.discharge_char = label_option(
            name, "discharge_char", discharge_char
        )
        self.full_char = label_option(name, "full_char", full_char)
        self.not_charging_char = label_option(
            name, "not_charging_char", not_charging_char
        )
        self.icons = labels_option(name, "icons", icons)
        self.thresholds = thresholds_option(
            name, "thresholds", thresholds, self.icons
        )
        self.format = check_labels_format(
            name,
            "format",
            check_format(
                name,
                "format",
                format,
                char="^",
                percent=0.5,
                hour=1,
                min=5,
                icon="x",
            ),
            {
                "char": (
                    self.charge_char,
                    self.discharge_char,
                    self.full_char,
                    self.not_charging_char,
                ),
                "icon": self.icons,
            },
        )
        check_number(name, "update_interval", update_interval)
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = _backend.status() if _backend is not None else None

    def _char(self, s: Any) -> Label:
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
        return format_pieces(
            self.format,
            {
                "char": self._char(s),
                "percent": s.percent,
                "icon": level(self.icons, s.percent, self.thresholds),
                "hour": minutes // 60,
                "min": minutes % 60,
            },
            default_size(self),
        )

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
