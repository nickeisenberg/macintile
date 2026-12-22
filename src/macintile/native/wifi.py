"""The Wi-Fi state, from CoreWLAN.

Since macOS 14 the network's name (SSID) is given only to apps with
Location Services permission; without it the name is empty. The rest
(power, signal) needs no permission.
"""

from __future__ import annotations

import logging
import subprocess
from typing import Any, NamedTuple

from CoreWLAN import CWWiFiClient

log = logging.getLogger(__name__)


class WifiStatus(NamedTuple):
    power: bool  # Wi-Fi is on
    connected: bool  # joined to a network
    ssid: str  # its name; "" if unknown (no Location permission)
    rssi: int  # signal strength in dBm (-30 strong .. -90 weak); 0: none


def _interface(interface: str | None) -> Any:
    client = CWWiFiClient.sharedWiFiClient()
    if interface is None:
        return client.interface()
    return client.interfaceWithName_(interface)


def status(interface: str | None = None) -> WifiStatus | None:
    """The state of the Wi-Fi interface named `interface`.

    None is the default one, e.g. en0. None if there is no such interface.
    """
    iface = _interface(interface)
    if iface is None:
        return None
    power = bool(iface.powerOn())
    rssi = int(iface.rssiValue()) if power else 0
    return WifiStatus(power, rssi != 0, str(iface.ssid() or ""), rssi)


def set_power(on: bool, interface: str | None = None) -> None:
    """Turn Wi-Fi on or off."""
    iface = _interface(interface)
    if iface is None:
        return
    ok, err = iface.setPower_error_(on, None)
    if not ok:
        log.info("could not turn Wi-Fi %s: %s", "on" if on else "off", err)


class Address(NamedTuple):
    ip: str  # "" when none
    router: str


def address(interface: str | None = None) -> Address:
    """The interface's IP address and router, from ipconfig."""
    iface = _interface(interface)
    name = str(iface.interfaceName()) if iface is not None else "en0"
    return Address(
        _ipconfig("getifaddr", name), _ipconfig("getoption", name, "router")
    )


def _ipconfig(*args: str) -> str:
    try:
        done = subprocess.run(
            ["ipconfig", *args], capture_output=True, text=True, timeout=1
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""
