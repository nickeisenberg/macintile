"""The Wi-Fi state, from CoreWLAN.

Since macOS 14 the network's name (SSID) is given only to apps with
Location Services permission; without it the name is empty. The rest
(power, signal) needs no permission.
"""

from __future__ import annotations

from typing import NamedTuple

from CoreWLAN import CWWiFiClient


class WifiStatus(NamedTuple):
    power: bool  # Wi-Fi is on
    connected: bool  # joined to a network
    ssid: str  # its name; "" if unknown (no Location permission)
    rssi: int  # signal strength in dBm (-30 strong .. -90 weak); 0: none


def status(interface: str | None = None) -> WifiStatus | None:
    """The state of the Wi-Fi interface named ``interface`` (None: the
    default one, e.g. en0); None if there is no such interface."""
    client = CWWiFiClient.sharedWiFiClient()
    iface = (
        client.interface()
        if interface is None
        else client.interfaceWithName_(interface)
    )
    if iface is None:
        return None
    power = bool(iface.powerOn())
    rssi = int(iface.rssiValue()) if power else 0
    return WifiStatus(power, rssi != 0, str(iface.ssid() or ""), rssi)
