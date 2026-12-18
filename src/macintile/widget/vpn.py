"""VPN: whether a VPN is connected."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from macintile.widget.base import (
    Context,
    Piece,
    Text,
    colour_option,
    to_pieces,
)
from macintile.widget.generic_poll_text import GenPollText
from macintile.widget.image import (
    icon,
    picture_option,
    render,
    size_option,
    text_option,
)

# a VPN that is off, drawn with ``image`` (no ``disconnected_image``)
FADED = 0.4

# What checks the VPN: ``macintile.native.vpn``, which the bar (``bars``)
# hands in, so widgets stay free of macOS.
_backend: Any = None


def use_backend(backend: Any) -> None:
    global _backend
    _backend = backend


class VPN(GenPollText):
    """Whether a VPN is connected, checked every ``update_interval``
    seconds in a thread of its own: ``text`` in ``connected_foreground``
    when it is, ``disconnected_text`` (default: ``text``) in
    ``disconnected_foreground`` when not. ``image``: an image file drawn
    where ``{image}`` is in ``text`` (given ``image``, ``text`` defaults
    to ``"{image}"``: the picture alone), and in ``disconnected_text``
    the ``disconnected_image``, or else ``image`` faded; both
    ``image_size`` points square (None: a bit taller than the text).
    Give it a ``mouse_callbacks``
    to open the VPN client, e.g. a VPN client's menu bar item with
    ``lazy.open_menu_bar_item(...)``.

    What counts as connected:

    - a VPN registered with the system (System Settings → VPN: the
      built-in IKEv2, IPsec and L2TP ones, and apps' Network Extension
      VPNs) whose state is Connected, as ``scutil --nc list`` shows;
    - otherwise a tunnel a client makes itself (OpenVPN, openconnect,
      wireguard-go, ...): a ``utunN`` interface that is UP, has an IPv4
      address, and carries IPv4 traffic (the default route, or any
      network route but its own, for split tunnels). One a client left
      behind on disconnecting, not UP or without routes, is off.

    ``service``: a registered VPN's name (or UUID): only it counts.
    ``interface``: e.g. ``"utun4"``: only that tunnel counts. (Given
    both, either.) ``exclude``: interface or service names never to
    count, e.g. another VPN's that is always up.

    Limits: it shows on or off only, not a client's own states
    (connecting, waiting for a login); with several VPNs up it can't tell
    which is which (pick one with ``interface``, ``service`` or
    ``exclude``); a kill switch made of firewall rules is not seen."""

    def __init__(
        self,
        *,
        text: str | None = None,
        disconnected_text: str | None = None,
        connected_foreground: str = "#7ec27e",
        disconnected_foreground: str = "#c25670",
        interface: str | None = None,
        exclude: str | Collection[str] = (),
        service: str | None = None,
        update_interval: float = 5.0,
        image: str | None = None,
        disconnected_image: str | None = None,
        image_size: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            self._check, update_interval=update_interval, **kwargs
        )
        self.image = picture_option("VPN", "image", image)
        self.disconnected_image = picture_option(
            "VPN", "disconnected_image", disconnected_image
        )
        self.image_size = size_option("VPN", "image_size", image_size)
        if text is None:
            text = "{image}" if self.image else "VPN"
        for option, value in (
            ("interface", interface),
            ("service", service),
            ("disconnected_text", disconnected_text),
        ):
            if value is not None and not isinstance(value, str):
                raise ValueError(f"VPN: {option} must be a string: {value!r}")
        if isinstance(exclude, str):
            exclude = (exclude,)
        if not all(isinstance(e, str) for e in exclude):
            raise ValueError(f"VPN: exclude must be names: {exclude!r}")
        self.text = text_option(
            "VPN", "text", text, "image", self.image, formatted=False
        )
        self.disconnected_text = text_option(
            "VPN",
            "disconnected_text",
            self.text if disconnected_text is None else disconnected_text,
            "disconnected_image or image",
            self.disconnected_image or self.image,
            formatted=False,
        )
        # checked here, so a bad colour fails the config
        self.connected_foreground = connected_foreground
        self.disconnected_foreground = disconnected_foreground
        self._colours = {
            True: colour_option(
                "VPN", "connected_foreground", connected_foreground
            ),
            False: colour_option(
                "VPN", "disconnected_foreground", disconnected_foreground
            ),
        }
        self.interface = interface
        self.exclude = frozenset(exclude)
        self.service = service
        self.connected: bool | None = None  # None: not checked yet

    def _check(self) -> Text | None:
        if _backend is None:
            return None
        self.connected = bool(
            _backend.connected(
                interface=self.interface,
                exclude=self.exclude,
                service=self.service,
            )
        )
        if self.connected:
            return Text(self.text, color=self.connected_foreground)
        return Text(self.disconnected_text, color=self.disconnected_foreground)

    def pieces(self, ctx: Context) -> list[Piece]:
        if not isinstance(self.value, Text):  # not checked yet, or "!"
            return to_pieces(self.value)
        size = self.image_size
        if self.connected:
            picture = icon(self, self.image, size)
            text = self.text
        else:
            picture = (
                icon(self, self.disconnected_image, size)
                if self.disconnected_image
                else icon(self, self.image, size, FADED)
            )
            text = self.disconnected_text
        return render(text, picture, self._colours[bool(self.connected)])
