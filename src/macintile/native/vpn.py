"""Whether a VPN is connected, from `scutil`, `ifconfig` and `netstat`.

Two kinds of VPN are looked for:

- VPNs registered with the system (the built-in IKEv2, IPsec and L2TP
  ones, and apps' Network Extension VPNs), whose state the system keeps:
  `scutil --nc list`. The public SystemConfiguration calls only see the
  built-in kinds, not Network Extension ones, which `scutil` lists too.
- Tunnels a client makes itself on a `utunN` interface (OpenVPN,
  openconnect, wireguard-go, ...), which the system knows nothing about:
  one counts as connected when it is UP, has an IPv4 address, and IPv4
  traffic is routed through it (the default route, or any network route
  but the tunnel's own host route, for split tunnels). A client that
  disconnects can leave its interface behind with its address but
  without UP or routes: that counts as off. macOS's own `utun`
  interfaces have only IPv6 link-local addresses, so they never count.

The parsing is in pure functions, fed the commands' output, so it can be
tested without a VPN.
"""

from __future__ import annotations

import logging
import re
import subprocess
from collections.abc import Collection
from typing import NamedTuple

log = logging.getLogger(__name__)


class Service(NamedTuple):
    """A VPN service registered with the system."""

    id: str  # its UUID
    name: str
    status: str  # "Connected", "Disconnected", "Connecting", ...

    @property
    def connected(self) -> bool:
        return self.status == "Connected"


class Interface(NamedTuple):
    name: str  # e.g. "utun4"
    up: bool  # has the UP flag
    ipv4: tuple[str, ...]  # its IPv4 addresses
    peers: tuple[str, ...]  # the other ends of point-to-point links


class Route(NamedTuple):
    destination: str  # "default", "10/8", "10.8.0.1", "0/1", ...
    gateway: str
    flags: str
    netif: str


_SERVICE = re.compile(
    r"^\*?\s*\((?P<status>[^)]*)\)\s+"
    r"(?P<id>[0-9A-Fa-f]{8}-[0-9A-Fa-f-]{27})\s+(?P<rest>.*)$"
)
_NAME = re.compile(r'"([^"]*)"')


def parse_services(text: str) -> list[Service]:
    """The services in `scutil --nc list`'s output.

    A line is e.g. `* (Connected)  <UUID> VPN (com.example.vpn) "Work"
    [VPN/...]`.
    """
    out = []
    for line in text.splitlines():
        m = _SERVICE.match(line.strip())
        if m is None:
            continue
        name = _NAME.search(m["rest"])
        out.append(Service(m["id"], name[1] if name else "", m["status"]))
    return out


_HEADER = re.compile(
    r"^(?P<name>[^\s:]+): flags=[0-9a-fA-F]+<(?P<flags>[^>]*)>"
)


def parse_ifconfig(text: str) -> list[Interface]:
    """The interfaces in `ifconfig`'s output, with their IPv4 addresses."""
    out: list[Interface] = []
    name = ""
    up = False
    ipv4: list[str] = []
    peers: list[str] = []

    def done() -> None:
        if name:
            out.append(Interface(name, up, tuple(ipv4), tuple(peers)))

    for line in text.splitlines():
        m = _HEADER.match(line)
        if m is not None:
            done()
            name, up = m["name"], "UP" in m["flags"].split(",")
            ipv4, peers = [], []
            continue
        words = line.split()
        if len(words) >= 2 and words[0] == "inet":
            ipv4.append(words[1])
            if len(words) >= 4 and words[2] == "-->":
                peers.append(words[3])
    done()
    return out


def parse_routes(text: str) -> list[Route]:
    """The routes in `netstat -rn -f inet`'s output."""
    out = []
    in_table = False
    for line in text.splitlines():
        words = line.split()
        if not words:
            in_table = False
            continue
        if words[0] == "Destination":
            in_table = True
            continue
        if in_table and len(words) >= 4:
            out.append(Route(*words[:4]))
    return out


def _host(destination: str) -> str:
    """A destination without its prefix length and scope.

    "10.8.0.1/32" -> "10.8.0.1".
    """
    return destination.split("/")[0].split("%")[0]


def _is_tunnel_route(route: Route, iface: Interface) -> bool:
    """Whether `route` sends traffic through the tunnel.

    Anything but the interface's own host and peer routes, multicast, broadcast
    and link-local, which macOS adds to any interface with an address.
    """
    if route.destination == "default":
        return True
    host = _host(route.destination)
    if host in iface.ipv4 or host in iface.peers:
        return False
    first = host.split(".")[0]
    if first.isdigit() and 224 <= int(first) <= 255:  # multicast, broadcast
        return False
    return not host.startswith("169.254")


def tunnel_up(iface: Interface, routes: list[Route]) -> bool:
    """Whether `iface` is a connected tunnel.

    UP, with an IPv4 address, and IPv4 traffic routed through it.
    """
    return (
        iface.up
        and bool(iface.ipv4)
        and any(
            r.netif == iface.name and _is_tunnel_route(r, iface)
            for r in routes
        )
    )


def _checks(interface: str | None, service: str | None) -> tuple[bool, bool]:
    """Which kinds to look at: (registered services, tunnels)."""
    if interface is None and service is None:
        return True, True
    return service is not None, interface is not None


def services_connected(
    services: list[Service],
    *,
    exclude: Collection[str] = (),
    service: str | None = None,
) -> bool:
    """Whether a registered VPN service is connected.

    Args:
        services: The registered services.
        exclude: Names or UUIDs that never count.
        service: A name or UUID: only that one counts.
    """
    return any(
        s.connected
        and s.name not in exclude
        and s.id not in exclude
        and (service is None or service in (s.name, s.id))
        for s in services
    )


def tunnels_connected(
    interfaces: list[Interface],
    routes: list[Route],
    *,
    interface: str | None = None,
    exclude: Collection[str] = (),
) -> bool:
    """Whether a `utun` tunnel is up.

    Args:
        interfaces: The network interfaces.
        routes: The routing table.
        interface: Only that tunnel counts.
        exclude: Interface names that never count.
    """
    return any(
        tunnel_up(i, routes)
        for i in interfaces
        if i.name not in exclude
        and (
            i.name == interface
            if interface is not None
            else i.name.startswith("utun")
        )
    )


def is_connected(
    services: list[Service],
    interfaces: list[Interface],
    routes: list[Route],
    *,
    interface: str | None = None,
    exclude: Collection[str] = (),
    service: str | None = None,
) -> bool:
    """Whether a VPN is connected.

    With neither `interface` nor `service`: any registered service connected,
    or any `utun` tunnel up. Given both, either counts.

    Args:
        services: The registered services.
        interfaces: The network interfaces.
        routes: The routing table.
        interface: Only that tunnel counts.
        exclude: Interface and service names (or UUIDs) that never count.
        service: A name or UUID: only that service counts.
    """
    check_services, check_tunnels = _checks(interface, service)
    return (
        check_services
        and services_connected(services, exclude=exclude, service=service)
    ) or (
        check_tunnels
        and tunnels_connected(
            interfaces, routes, interface=interface, exclude=exclude
        )
    )


def _run(*args: str) -> str:
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired) as e:
        log.info("%s failed: %s", args[0], e)
        return ""
    return done.stdout


def connected(
    interface: str | None = None,
    exclude: Collection[str] = (),
    service: str | None = None,
) -> bool:
    """Whether a VPN is connected now (see `is_connected`).

    The commands that cannot change the answer are not run.
    """
    check_services, check_tunnels = _checks(interface, service)
    if check_services and services_connected(
        parse_services(_run("scutil", "--nc", "list")),
        exclude=exclude,
        service=service,
    ):
        return True
    return check_tunnels and tunnels_connected(
        parse_ifconfig(_run("ifconfig")),
        parse_routes(_run("netstat", "-rn", "-f", "inet")),
        interface=interface,
        exclude=exclude,
    )
