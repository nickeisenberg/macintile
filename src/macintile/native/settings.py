"""System Settings, opened at one of its pages."""

from __future__ import annotations

import logging
import subprocess

log = logging.getLogger(__name__)

# the pages a widget's menu opens, by short name; "" the app itself
PAGES = {
    "": "",
    "wifi": "com.apple.wifi-settings-extension",
    "bluetooth": "com.apple.BluetoothSettings",
    "sound": "com.apple.Sound-Settings.extension",
    "displays": "com.apple.Displays-Settings.extension",
    "focus": "com.apple.Focus-Settings.extension",
    "battery": "com.apple.Battery-Settings.extension",
    "control_center": "com.apple.ControlCenter-Settings.extension",
}


def open_page(page: str = "") -> None:
    """Open System Settings at ``page`` (a key of ``PAGES``)."""
    if page not in PAGES:
        log.info(
            "open_settings: no page %r (one of %s)", page, ", ".join(PAGES)
        )
        return
    subprocess.Popen(["open", f"x-apple.systempreferences:{PAGES[page]}"])
