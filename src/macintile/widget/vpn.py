"""VPN: whether a VPN is connected."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from macintile.widget.base import (
    Context,
    Label,
    Piece,
    Text,
    label_option,
)
from macintile.widget.generic_poll_text import GenPollText

# how opaque ``text`` is while off, with no ``disconnected_text`` of its
# own
FADED = 0.4
# ``text`` when not given: "VPN" in green
DEFAULT_TEXT = Text("VPN", color="#7ec27e")

# What checks the VPN: ``macintile.native.vpn``, which the bar (``bars``)
# hands in, so widgets stay free of macOS.
_backend: Any = None


def use_backend(backend: Any) -> None:
    """Set where the widget reads its state from.

    The bar sets the macOS one; the widget module itself imports no AppKit, so
    tests can pass a fake.
    """
    global _backend
    _backend = backend


class VPN(GenPollText):
    """Whether a VPN is connected.

    Checked every `update_interval` seconds in a thread of its own. Give it
    `mouse_callbacks` to open the VPN client, e.g. its menu bar item with
    `lazy.open_menu_bar_item(...)`.

    What counts as connected:

    - a VPN registered with the system (System Settings > VPN: the built-in
      IKEv2, IPsec and L2TP ones, and apps' Network Extension VPNs) whose
      state is Connected, as `scutil --nc list` shows;
    - otherwise a tunnel a client makes itself (OpenVPN, openconnect,
      wireguard-go, ...): a `utunN` interface that is UP, has an IPv4
      address, and carries IPv4 traffic (the default route, or any network
      route but its own, for split tunnels). One a client left behind on
      disconnecting, not UP or without routes, is off.

    Limits: it shows on or off only, not a client's own states (connecting,
    waiting for a login); with several VPNs up it can't tell which is which
    (pick one with `interface`, `service` or `exclude`); a kill switch made of
    firewall rules is not seen.

    Args:
        text: Shown while connected: a `Label` (a string in the widget's
            `foreground`, a `Text` or a `Picture`). Default: "VPN" in green.
        disconnected_text: Shown while not connected: a `Label`. None: `text`
            faded.
        interface: A tunnel, e.g. `"utun4"`: only it counts.
        exclude: Interface or service names never to count, e.g. another
            VPN's that is always up.
        service: A registered VPN's name or UUID: only it counts. Given both
            `interface` and `service`, either counts.
        update_interval: Seconds between checks.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        *,
        text: Label = DEFAULT_TEXT,
        disconnected_text: Label | None = None,
        interface: str | None = None,
        exclude: str | Collection[str] = (),
        service: str | None = None,
        update_interval: float = 5.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            self._check, update_interval=update_interval, **kwargs
        )
        for option, value in (
            ("interface", interface),
            ("service", service),
        ):
            if value is not None and not isinstance(value, str):
                raise ValueError(f"VPN: {option} must be a string: {value!r}")
        if isinstance(exclude, str):
            exclude = (exclude,)
        if not all(isinstance(e, str) for e in exclude):
            raise ValueError(f"VPN: exclude must be names: {exclude!r}")
        self.text = label_option("VPN", "text", text)
        self.disconnected_text = (
            None
            if disconnected_text is None
            else label_option("VPN", "disconnected_text", disconnected_text)
        )
        self.interface = interface
        self.exclude = frozenset(exclude)
        self.service = service
        self.connected: bool | None = None  # None: not checked yet

    def _check(self) -> Label | None:
        if _backend is None:
            return None
        self.connected = bool(
            _backend.connected(
                interface=self.interface,
                exclude=self.exclude,
                service=self.service,
            )
        )
        if self.connected or self.disconnected_text is None:
            return self.text
        return self.disconnected_text

    def pieces(self, ctx: Context) -> list[Piece]:
        pieces = super().pieces(ctx)
        if self.connected is False and self.disconnected_text is None:
            return [self._faded(p) for p in pieces]
        return pieces

    def _faded(self, p: Piece) -> Piece:
        """`p` drawn `FADED` as opaque.

        Its colour (or the widget's foreground), its background, its picture.
        """

        def fade(rgba: Any) -> Any:
            r, g, b, a = rgba
            return (r, g, b, a * FADED)

        if p.image is not None:
            return p._replace(
                image=p.image._replace(alpha=p.image.alpha * FADED)
            )
        return p._replace(
            color=fade(p.color or self.foreground),
            background=None if p.background is None else fade(p.background),
        )
