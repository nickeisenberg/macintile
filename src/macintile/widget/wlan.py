"""Wlan: the Wi-Fi network and its signal, like qtile's."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from macintile.popup import Entry, Item, Separator
from macintile.widget.base import (
    Context,
    Piece,
    Widget,
    check_format,
    icons_option,
    level_icon,
)
from macintile.widget.image import (
    icon,
    picture_option,
    pictures_option,
    render,
    size_option,
    text_option,
)

log = logging.getLogger(__name__)

# What reads the Wi-Fi state: ``macintile.native.wifi``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None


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
    dBm, ``{icon}`` the one of ``icons`` for the signal (the signal cut
    into as many equal slices as there are icons, the weakest first; ""
    without ``icons``), ``{image}`` the one of ``images`` (image files,
    picked by the signal as ``icons`` are; one file: always it), drawn
    ``image_size`` points square (None: a bit taller than the text);
    given ``images``, ``format`` defaults to ``"{image}"``: the picture
    alone. The name needs Location Services permission for
    macintile (macOS 14 and later); without it ``{essid}`` is empty.
    ``disconnected_message``: shown when not joined to a network;
    ``off_message``: when Wi-Fi is off; ``disconnected_image`` and
    ``off_image`` go where ``{image}`` is in them (given one, its
    message defaults to ``"{image}"``). ``interface``: e.g. "en0"; None:
    the default one. A click opens a menu under it: Wi-Fi on or off, the
    network, its signal, IP address and router, and the Wi-Fi settings
    (where other networks are joined)."""

    def __init__(
        self,
        *,
        format: str | None = None,
        icons: Sequence[str] = (),
        disconnected_message: str | None = None,
        off_message: str | None = None,
        interface: str | None = None,
        update_interval: float = 5.0,
        images: str | Sequence[str] | None = None,
        disconnected_image: str | None = None,
        off_image: str | None = None,
        image_size: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.images = pictures_option("Wlan", "images", images)
        self.disconnected_image = picture_option(
            "Wlan", "disconnected_image", disconnected_image
        )
        self.off_image = picture_option("Wlan", "off_image", off_image)
        self.image_size = size_option("Wlan", "image_size", image_size)
        if format is None:
            format = "{image}" if self.images else "{percent:2.0%}"
        if disconnected_message is None:
            disconnected_message = (
                "{image}" if self.disconnected_image else "Disconnected"
            )
        if off_message is None:
            off_message = "{image}" if self.off_image else "Wi-Fi off"
        self.format = text_option(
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
                image="",
            ),
            "images",
            self.images,
        )
        self.icons = icons_option("Wlan", "icons", icons)
        self.disconnected_message = text_option(
            "Wlan",
            "disconnected_message",
            disconnected_message,
            "disconnected_image",
            self.disconnected_image,
            formatted=False,
        )
        self.off_message = text_option(
            "Wlan",
            "off_message",
            off_message,
            "off_image",
            self.off_image,
            formatted=False,
        )
        self.interface = interface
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
        size = self.image_size
        if not s.power:
            return render(self.off_message, icon(self, self.off_image, size))
        if not s.connected:
            return render(
                self.disconnected_message,
                icon(self, self.disconnected_image, size),
            )
        percent = quality(s.rssi)
        return render(
            self.format,
            icon(self, level_icon(self.images, percent) or None, size),
            fields={
                "essid": s.ssid,
                "percent": percent,
                "rssi": s.rssi,
                "icon": level_icon(self.icons, percent),
            },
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
