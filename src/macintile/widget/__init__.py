"""Bar widgets, named like qtile's `libqtile.widget`.

`from macintile import widget`, then `widget.GroupBox()`.
"""

from macintile.widget.applelogo import AppleLogo
from macintile.widget.appmenu import AppMenu, AppName
from macintile.widget.base import (
    AppIcon,
    FileIcon,
    Label,
    Picture,
    Symbol,
    Text,
    Widget,
)
from macintile.widget.battery import Battery
from macintile.widget.clock import Clock
from macintile.widget.controlcenter import ControlCenter
from macintile.widget.currentlayout import CurrentLayout
from macintile.widget.generic_poll_text import GenPollText
from macintile.widget.groupbox import GroupBox
from macintile.widget.image import Image
from macintile.widget.menu import Menu
from macintile.widget.sep import Sep
from macintile.widget.spacer import Spacer
from macintile.widget.textbox import TextBox
from macintile.widget.volume import Volume
from macintile.widget.vpn import VPN
from macintile.widget.windowname import WindowName
from macintile.widget.wlan import Wlan

__all__ = [
    "VPN",
    "AppIcon",
    "AppMenu",
    "AppName",
    "AppleLogo",
    "Battery",
    "Clock",
    "ControlCenter",
    "CurrentLayout",
    "FileIcon",
    "GenPollText",
    "GroupBox",
    "Image",
    "Label",
    "Menu",
    "Picture",
    "Sep",
    "Spacer",
    "Symbol",
    "Text",
    "TextBox",
    "Volume",
    "Widget",
    "WindowName",
    "Wlan",
]
