"""The VPN widget and the parsing behind it, fed captured command output."""

from __future__ import annotations

import time
from typing import Any, cast

import pytest

from macintile import widget
from macintile.native import vpn
from macintile.widget.base import Context, Icon, Picture, Piece, Text

NO_CTX = cast(Context, None)  # the widget ignores it

UTUN_MACOS = """\
utun0: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
\tinet6 fe80::1%utun0 prefixlen 64 scopeid 0x1a
\tnd6 options=201<PERFORMNUD,DAD>
"""

UTUN_STALE = """\
utun4: flags=8050<POINTOPOINT,RUNNING,MULTICAST> mtu 1400
\tinet 203.0.113.7 --> 203.0.113.7 netmask 0xffffffff
"""

UTUN_UP = """\
utun4: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1400
\tinet 10.8.0.6 --> 10.8.0.5 netmask 0xffffffff
"""

UTUN5_UP = """\
utun5: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1280
\tinet 100.64.0.9 --> 100.64.0.9 netmask 0xffffffff
"""

EN0 = """\
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tether 00:00:5e:00:53:01
\tinet 198.51.100.20 netmask 0xffffff00 broadcast 198.51.100.255
"""


def routes(*rows: str) -> str:
    return (
        "Routing tables\n\nInternet:\n"
        "Destination        Gateway            Flags        Netif Expire\n"
        "default            198.51.100.1       UGScg          en0\n"
        "127.0.0.1          127.0.0.1          UH             lo0\n"
        "198.51.100         link#15            UCS            en0      !\n"
        + "".join(r + "\n" for r in rows)
    )


# what macOS adds to any utun with an IPv4 address: not a tunnel route
UTUN4_OWN = (
    "10.8.0.5           10.8.0.6           UH                  utun4",
    "224.0.0/4          link#22            UmCSI               utun4",
    "255.255.255.255/32 link#22            UCSI                utun4",
)


def connected(ifconfig: str, netstat: str, services: str = "", **kw: Any):
    return vpn.is_connected(
        vpn.parse_services(services),
        vpn.parse_ifconfig(ifconfig),
        vpn.parse_routes(netstat),
        **kw,
    )


def test_parse_ifconfig():
    ifaces = vpn.parse_ifconfig(UTUN_MACOS + UTUN_STALE + EN0)
    assert ifaces == [
        vpn.Interface("utun0", True, (), ()),
        vpn.Interface("utun4", False, ("203.0.113.7",), ("203.0.113.7",)),
        vpn.Interface("en0", True, ("198.51.100.20",), ()),
    ]


def test_parse_routes():
    rs = vpn.parse_routes(routes("10/8  10.8.0.5  UGSc  utun4"))
    assert rs[0] == vpn.Route("default", "198.51.100.1", "UGScg", "en0")
    assert rs[-1] == vpn.Route("10/8", "10.8.0.5", "UGSc", "utun4")


def test_stale_interface_without_up_is_off():
    # left behind by a client that disconnected: address, no UP, no routes
    assert not connected(UTUN_MACOS + UTUN_STALE + EN0, routes())
    # not UP, even with a route left over
    stale_route = "default  link#22  UCSIg  utun4"
    assert not connected(UTUN_STALE, routes(stale_route))


def test_up_tunnel_with_the_default_route_is_on():
    rows = ("default            link#22            UCSIg               utun4",)
    assert connected(UTUN_MACOS + UTUN_UP + EN0, routes(*rows, *UTUN4_OWN))


def test_split_tunnel_network_route_is_on():
    for row in (
        "10/8               10.8.0.5           UGSc                utun4",
        "0/1                10.8.0.5           UGSc                utun4",
        "192.0.2.10/32      10.8.0.5           UGSc                utun4",
    ):
        assert connected(UTUN_UP + EN0, routes(row, *UTUN4_OWN)), row


def test_only_its_own_host_route_is_off():
    assert not connected(UTUN_UP + EN0, routes(*UTUN4_OWN))
    assert not connected(UTUN_UP, routes())


def test_ipv6_only_utun_is_off():
    rows = ("default            link#26            UCSIg               utun0",)
    assert not connected(UTUN_MACOS, routes(*rows))


def test_interface_and_exclude():
    ifconfig = UTUN_UP + UTUN5_UP + EN0
    netstat = routes(
        "100.64/10          link#23            UCS                 utun5",
    )
    assert connected(ifconfig, netstat)
    assert connected(ifconfig, netstat, interface="utun5")
    assert not connected(ifconfig, netstat, interface="utun4")
    assert not connected(ifconfig, netstat, exclude={"utun5"})
    # only utunN counts, unless asked for by name
    assert not connected(EN0, routes())
    assert connected(EN0, routes(), interface="en0")


SERVICES = """\
Available network connection services in the current set (*=enabled):
* (Disconnected)   2E5B1C4A-0D3F-4E6A-9B7C-1A2B3C4D5E6F IPSec              "Office"                         [IPSec]
* (Connected)      7F3E2D1C-0B9A-4877-A665-5F4E3D2C1B0A VPN (com.example.vpn) "Example VPN"                 [VPN/com.example.vpn]
"""  # noqa: E501


def test_parse_services():
    assert vpn.parse_services(SERVICES) == [
        vpn.Service(
            "2E5B1C4A-0D3F-4E6A-9B7C-1A2B3C4D5E6F", "Office", "Disconnected"
        ),
        vpn.Service(
            "7F3E2D1C-0B9A-4877-A665-5F4E3D2C1B0A", "Example VPN", "Connected"
        ),
    ]
    header = SERVICES.splitlines()[0]
    assert vpn.parse_services(header) == []


def test_system_service_connected_is_on():
    assert connected("", "", SERVICES)
    assert connected("", "", SERVICES, service="Example VPN")
    assert connected(
        "", "", SERVICES, service="7F3E2D1C-0B9A-4877-A665-5F4E3D2C1B0A"
    )
    assert not connected("", "", SERVICES, service="Office")
    assert not connected("", "", SERVICES, exclude={"Example VPN"})
    # a named interface: only that tunnel counts
    assert not connected("", "", SERVICES, interface="utun4")
    # a named service: a tunnel doesn't count
    tunnel = routes("default  link#22  UCSIg  utun4")
    assert connected(UTUN_UP, tunnel)
    assert not connected(UTUN_UP, tunnel, SERVICES, service="Office")


class FakeVPN:
    def __init__(self, value: bool):
        self.value = value
        self.calls: list[dict[str, Any]] = []

    def connected(self, **kw: Any) -> bool:
        self.calls.append(kw)
        return self.value


def wait_for(w: widget.Widget) -> None:
    w.poll()
    for _ in range(200):
        if w.changed:
            w.changed = False
            return
        time.sleep(0.01)
    raise AssertionError("the poll never finished")


GREEN = Text("x", color="#7ec27e").color
RED = Text("x", color="#c25670").color


def test_vpn_widget(monkeypatch):
    from macintile.widget import vpn as vpn_widget

    backend = FakeVPN(True)
    monkeypatch.setattr(vpn_widget, "_backend", backend)
    w = widget.VPN(exclude="utun5", update_interval=2)
    assert w.update_interval == 2
    assert w.pieces(NO_CTX) == []
    wait_for(w)
    assert w.pieces(NO_CTX) == [Piece("VPN", GREEN)]
    assert backend.calls == [
        {"interface": None, "exclude": frozenset({"utun5"}), "service": None}
    ]
    backend.value = False
    wait_for(w)
    # no disconnected_text: text, faded
    assert GREEN is not None
    r, g, b, a = GREEN
    assert w.pieces(NO_CTX) == [Piece("VPN", (r, g, b, a * vpn_widget.FADED))]

    w = widget.VPN(
        text=Text("on", color="#f00"),
        disconnected_text=Text("off", color="#c25670"),
    )
    wait_for(w)
    assert w.pieces(NO_CTX) == [Piece("off", RED)]
    w = widget.VPN(text="on", foreground="#ffffff")  # a string
    backend.value = True
    wait_for(w)
    assert w.pieces(NO_CTX) == [Piece("on")]  # the widget's foreground
    backend.value = False
    wait_for(w)
    faded = (1.0, 1.0, 1.0, vpn_widget.FADED)
    assert w.pieces(NO_CTX) == [Piece("on", faded)]
    w = widget.VPN(text=Text("on", color="#ffffff", background="#000000"))
    wait_for(w)
    assert w.pieces(NO_CTX) == [
        Piece("on", faded, (0.0, 0.0, 0.0, vpn_widget.FADED))
    ]


def test_vpn_widget_keeps_mouse_callbacks():
    clicked = []
    w = widget.VPN(mouse_callbacks={"Button1": clicked.append})
    w.click(cast(Context, type("Ctx", (), {"wm": "wm"})()), None, 1)
    assert clicked == ["wm"]


def test_vpn_widget_bad_options():
    with pytest.raises(ValueError, match="text"):
        widget.VPN(text=cast(Any, 3))
    with pytest.raises(ValueError, match="exclude"):
        widget.VPN(exclude=cast(Any, [1]))
    with pytest.raises(ValueError, match="interface"):
        widget.VPN(interface=cast(Any, 4))
    with pytest.raises(TypeError, match="connected_foreground"):
        widget.VPN(**cast(Any, {"connected_foreground": "#0f0"}))


def test_vpn_widget_pictures(monkeypatch):
    from macintile.widget import vpn as vpn_widget

    def pic(path, alpha=1.0):
        return Piece(path, image=Icon("file", path, 20.0, None, alpha))

    backend = FakeVPN(True)
    monkeypatch.setattr(vpn_widget, "_backend", backend)
    w = widget.VPN(text=Picture("/v.png", size=20))
    wait_for(w)
    assert w.pieces(NO_CTX) == [pic("/v.png")]
    backend.value = False
    wait_for(w)
    # off, with no disconnected_text: the same picture, faded
    assert w.pieces(NO_CTX) == [pic("/v.png", vpn_widget.FADED)]

    w = widget.VPN(
        text=Picture("/v.png", size=20),
        disconnected_text=Picture("/x.png", size=20),
    )
    wait_for(w)
    assert w.pieces(NO_CTX) == [pic("/x.png")]
    w = widget.VPN(text=Picture("/v.png", size=20), disconnected_text="")
    wait_for(w)
    assert w.pieces(NO_CTX) == []  # hidden while off
