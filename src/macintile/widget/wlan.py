"""Wlan: the Wi-Fi network and its signal, like qtile's."""

from __future__ import annotations

import logging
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
    to_pieces,
)

log = logging.getLogger(__name__)

# What reads the Wi-Fi state: ``macintile.native.wifi``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None


def use_backend(backend: Any) -> None:
    """Set where the widget reads its state from.

    The bar sets the macOS one; the widget module itself imports no AppKit, so
    tests can pass a fake.
    """
    global _backend
    _backend = backend


def quality(rssi: int) -> float:
    """Signal strength as 0..1.

    -100 dBm or weaker is 0, -50 or stronger is 1.
    """
    return max(0.0, min(1.0, (rssi + 100) / 50))


class Wlan(Widget):
    """The Wi-Fi state.

    A click opens a menu under it: Wi-Fi on or off, the network, its signal,
    IP address and router, and the Wi-Fi settings (where other networks are
    joined).

    Args:
        format: What it shows. Its fields: `{essid}`, the network's name;
            `{percent}`, the signal as 0..1 (`{percent:2.0%}` shows "80%");
            `{rssi}`, the signal in dBm; `{icon}`, the one of `icons` for the
            signal ("" without `icons`). The name needs Location Services
            permission for macintile (macOS 14 and later); without it
            `{essid}` is empty.
        icons: `{icon}` by the signal, weakest first. Each is a `Label`: a
            string, a `Text` or a `Picture`.
        thresholds: Where each of `icons` but the first starts, 0..1. None:
            equal slices.
        disconnected_message: Shown when not joined to a network: a `Label`.
        off_message: Shown when Wi-Fi is off: a `Label`.
        interface: The Wi-Fi interface, e.g. "en0". None: the default one.
        update_interval: Seconds between updates.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        *,
        format: str = "{percent:2.0%}",
        icons: Sequence[Label] = (),
        thresholds: Sequence[float] | None = None,
        disconnected_message: Label = "Disconnected",
        off_message: Label = "Wi-Fi off",
        interface: str | None = None,
        update_interval: float = 5.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.icons = labels_option("Wlan", "icons", icons)
        self.thresholds = thresholds_option(
            "Wlan", "thresholds", thresholds, self.icons
        )
        self.disconnected_message = label_option(
            "Wlan", "disconnected_message", disconnected_message
        )
        self.off_message = label_option("Wlan", "off_message", off_message)
        self.format = check_labels_format(
            "Wlan",
            "format",
            check_format(
                "Wlan",
                "format",
                format,
                essid="x",
                percent=0.5,
                rssi=-50,
                icon="x",
            ),
            {"icon": self.icons},
        )
        self.interface = interface
        check_number("Wlan", "update_interval", update_interval)
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = (
            _backend.status(self.interface) if _backend is not None else None
        )

    def pieces(self, ctx: Context) -> list[Piece]:
        s = self._status
        if s is None:
            return []
        if not s.power:
            return to_pieces(self.off_message, default_size(self))
        if not s.connected:
            return to_pieces(self.disconnected_message, default_size(self))
        percent = quality(s.rssi)
        return format_pieces(
            self.format,
            {
                "essid": s.ssid,
                "percent": percent,
                "rssi": s.rssi,
                "icon": level(self.icons, percent, self.thresholds),
            },
            default_size(self),
        )

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1 and _backend is not None:
            ctx.wm.show_popup(self.menu(ctx.wm), self.popup)

    def menu(self, wm: Any) -> list[Entry]:
        b, name = _backend, self.interface
        s = b.status(name)
        settings = Item("Wi-Fi Settings…", lambda: wm.open_settings("wifi"))
        if s is None:
            return [settings]
        entries: list[Entry] = [
            Item("Wi-Fi", lambda: b.set_power(not s.power, name), s.power),
            Separator(),
        ]
        if s.power and s.connected:
            a = b.address(name)
            entries.append(Item(s.ssid or "Connected", None, True))
            entries.append(
                Item(f"Signal: {quality(s.rssi):.0%} ({s.rssi} dBm)")
            )
            if a.ip:
                entries.append(Item(f"IP Address: {a.ip}"))
            if a.router:
                entries.append(Item(f"Router: {a.router}"))
            entries.append(Separator())
        elif s.power:
            entries += [Item("Not Connected"), Separator()]
        entries.append(settings)
        return entries
