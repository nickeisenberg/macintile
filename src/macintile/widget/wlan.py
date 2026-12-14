"""Wlan: the Wi-Fi network and its signal, like qtile's."""

from __future__ import annotations

import logging
from typing import Any

from macintile.widget.base import (
    CONTROL_CENTER,
    Context,
    Piece,
    Widget,
    check_format,
)

log = logging.getLogger(__name__)

# What reads the Wi-Fi state: ``macintile.native.wifi``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None

# the system's Wi-Fi menu: Control Center's icon in the menu bar
WIFI_ITEM = "com.apple.menuextra.wifi"


def use_backend(backend: Any) -> None:
    global _backend
    _backend = backend


def quality(rssi: int) -> float:
    """Signal strength as 0..1: -100 dBm or weaker is 0, -50 or
    stronger is 1."""
    return max(0.0, min(1.0, (rssi + 100) / 50))


class Wlan(Widget):
    """The Wi-Fi state, every ``update_interval`` seconds.

    ``format``: ``{essid}`` the network's name, ``{percent}`` the signal
    as 0..1 (``{percent:2.0%}`` shows "80%"), ``{rssi}`` the signal in
    dBm. The name needs Location Services permission for macintile
    (macOS 14 and later); without it ``{essid}`` is empty.
    ``disconnected_message``: shown when not joined to a network;
    ``off_message``: when Wi-Fi is off. ``interface``: e.g. "en0"; None:
    the default one. A click opens the system's Wi-Fi menu under it, as
    the Wi-Fi icon in the menu bar does."""

    def __init__(
        self,
        *,
        format: str = "{percent:2.0%}",
        disconnected_message: str = "Disconnected",
        off_message: str = "Wi-Fi off",
        interface: str | None = None,
        update_interval: float = 5.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.format = check_format(
            "Wlan", "format", format, essid="x", percent=0.5, rssi=-50
        )
        self.disconnected_message = disconnected_message
        self.off_message = off_message
        self.interface = interface
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = (
            _backend.status(self.interface) if _backend is not None else None
        )

    def text(self) -> str:
        s = self._status
        if s is None:
            return ""
        if not s.power:
            return self.off_message
        if not s.connected:
            return self.disconnected_message
        return self.format.format(
            essid=s.ssid, percent=quality(s.rssi), rssi=s.rssi
        )

    def pieces(self, ctx: Context) -> list[Piece]:
        text = self.text()
        return [Piece(text)] if text else []

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_menu_bar_item(CONTROL_CENTER, WIFI_ITEM)
