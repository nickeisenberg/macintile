"""Bar widgets, named like qtile's ``libqtile.widget``:
``from macintile import widget``, then ``widget.GroupBox()``."""

from macintile.widget.appmenu import AppMenu
from macintile.widget.base import Text, Widget
from macintile.widget.battery import Battery
from macintile.widget.groupbox import GroupBox
from macintile.widget.text import (
    AppleLogo,
    Clock,
    ControlCenter,
    CurrentLayout,
    GenPollText,
    Sep,
    Spacer,
    TextBox,
    WindowName,
)
from macintile.widget.volume import Volume
from macintile.widget.vpn import VPN
from macintile.widget.wlan import Wlan

__all__ = [
    "VPN",
    "AppMenu",
    "AppleLogo",
    "Battery",
    "Clock",
    "ControlCenter",
    "CurrentLayout",
    "GenPollText",
    "GroupBox",
    "Sep",
    "Spacer",
    "Text",
    "TextBox",
    "Volume",
    "Widget",
    "WindowName",
    "Wlan",
]
