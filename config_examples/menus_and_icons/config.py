"""Menus and icons: a light bar with an Apple menu of your own, quick-launch
buttons and level icons, and classic-Mac popups. The apple is a picture of
our own, apple.png; the rest are icons macOS already has (apps' own icons,
Finder's and SF Symbols).

The bar takes the place of the macOS menu bar: set System Settings >
Control Center > "Automatically hide and show the menu bar" to Always.
mod+ctrl+b hides the bar, to reach the menu bar, and shows it again.

Copy this file to ~/.config/macintile/config.py, and apple.png next to it,
or try it with
`macintile -c <this file> run`.
"""

import os

from macintile import bar, widget
from macintile.config import Group, Key, Match, Screen
from macintile.layout import Columns, Floating, MonadTall
from macintile.lazy import lazy
from macintile.popup import (
    Applications,
    Folder,
    Item,
    Keys,
    RecentItems,
    Separator,
    Submenu,
    Windows,
)
from macintile.popupstyle import RetroStyle
from macintile.widget import AppIcon, FileIcon, Picture, Symbol


# -- apps ---------------------------------------------------------------------
def _find_app(name):
    for d in ("/Applications", os.path.expanduser("~/Applications")):
        path = os.path.join(d, f"{name}.app")
        if os.path.exists(path):
            return path
    return None


terminal = "open -a Terminal"
for _name in ("Alacritty", "Ghostty"):
    if _app := _find_app(_name):
        terminal = f"open -na '{_app}'"
        break

# A new browser window (in the current group), like qtile's `google-chrome`.
browser = "open -a Safari"
for _name in ("Google Chrome", "Firefox"):
    if _app := _find_app(_name):
        browser = f"open -na '{_app}' --args --new-window"
        break

# -- the bar ------------------------------------------------------------------
BG, FG, DIM, ACCENT = "#ececec", "#1d1d1f", "#8e8e93", "#0a64d2"

# Other popup styles: NativeStyle() (macOS's own menus, the default),
# TerminalStyle(), FlatStyle(), RetroStyle(theme="win95").
POPUP = RetroStyle(theme="mac", icon_size=16)

LOG_OUT = "osascript -e 'tell application \"System Events\" to log out'"

# The Apple menu: a line is an Item (runs its action), a Submenu (opens
# more lines) or a Separator. Applications(), Folder(), RecentItems() and
# Windows() make their lines as the menu opens, each with its own icon.
MENU = [
    Submenu("Applications", Applications(), icon=Symbol("square.grid.3x3")),
    Submenu("Documents", Folder("~/Documents"), icon=FileIcon("~/Documents")),
    Submenu("Downloads", Folder("~/Downloads"), icon=FileIcon("~/Downloads")),
    Submenu("Recent", RecentItems("documents"), icon=Symbol("clock")),
    Submenu("Windows", Windows(), icon=Symbol("macwindow")),
    Separator(),
    Item("Terminal", lazy.spawn(terminal), icon=AppIcon("Terminal")),
    Item("Browser", lazy.spawn(browser), icon=AppIcon("Safari")),
    Separator(),
    Item("Sleep", lazy.spawn("pmset sleepnow"), icon=Symbol("moon")),
    Item("Log Out...", lazy.spawn(LOG_OUT), icon=Symbol("power")),
]


def launcher(app, command):
    """A quick-launch button: the app's own icon; a click runs command."""
    return widget.Image(
        app=app, size=18, mouse_callbacks={"Button1": lazy.spawn(command)}
    )


def make_bar():
    return bar.Bar(
        [
            widget.Menu(
                Picture("apple.png", size=18),  # next to this file
                entries=MENU,
                popup=POPUP,
            ),
            launcher("Terminal", terminal),
            launcher("Safari", browser),
            widget.GroupBox(
                active=FG,
                inactive=DIM,
                highlight_method="block",
                this_current_screen_border=ACCENT,
                this_screen_border=DIM,
                other_screen_border="#d0d0d4",
                block_highlight_text_color="#ffffff",
                spacing=4,
            ),
            widget.CurrentLayout(foreground=ACCENT),
            widget.WindowName(fmt="{app}: {name}"),
            widget.Spacer(),
            # level icons: the first below the first threshold, and so on
            widget.Volume(
                format="{icon} {percent:2.0%}",
                icons=[
                    Symbol("speaker.wave.1", color=FG),
                    Symbol("speaker.wave.2", color=FG),
                    Symbol("speaker.wave.3", color=FG),
                ],
                thresholds=[0.33, 0.66],
                mute_message=Symbol("speaker.slash", color=FG),
                popup=POPUP,
            ),
            widget.Battery(
                format="{char}{icon} {percent:2.0%}",
                icons=[
                    Symbol("battery.25", color="#d70015"),
                    Symbol("battery.50", color=FG),
                    Symbol("battery.75", color=FG),
                    Symbol("battery.100", color=FG),
                ],
                thresholds=[0.2, 0.5, 0.8],
                charge_char=Symbol("bolt.fill", color=FG),
                discharge_char="",
                full_char="",
                not_charging_char="",
                popup=POPUP,
            ),
            widget.ControlCenter(popup=POPUP),
            widget.Clock(format="%a %d %b  %H:%M"),
        ],
        26,
        background=BG,
    )


widget_defaults = dict(fontsize=13, foreground=FG, padding=6)

# One bar per display: screens[0] is the main one, then the others left
# to right.
screens = [Screen(top=make_bar()) for _ in range(2)]

# The bar shows the groups and layout: none in the menu bar.
screen_indicator = None

# -- the rest: the same in every example --------------------------------------
mod = "mod1"  # alt / option

keys = [
    # focus
    Key(["control"], "h", lazy.layout.left(), desc="Focus left"),
    Key(["control"], "l", lazy.layout.right(), desc="Focus right"),
    Key(["control"], "j", lazy.layout.down(), desc="Focus down"),
    Key(["control"], "k", lazy.layout.up(), desc="Focus up"),
    # move
    Key(
        [mod, "control"],
        "h",
        lazy.layout.shuffle_left(),
        desc="Move window left",
    ),
    Key(
        [mod, "control"],
        "l",
        lazy.layout.shuffle_right(),
        desc="Move window right",
    ),
    Key(
        [mod, "control"],
        "j",
        lazy.layout.shuffle_down(),
        desc="Move window down",
    ),
    Key(
        [mod, "control"], "k", lazy.layout.shuffle_up(), desc="Move window up"
    ),
    # resize
    Key([mod, "shift"], "h", lazy.layout.grow_left(), desc="Grow window left"),
    Key(
        [mod, "shift"], "l", lazy.layout.grow_right(), desc="Grow window right"
    ),
    Key([mod, "shift"], "j", lazy.layout.grow_down(), desc="Grow window down"),
    Key([mod, "shift"], "k", lazy.layout.grow_up(), desc="Grow window up"),
    Key([mod], "n", lazy.layout.normalize(), desc="Reset all window sizes"),
    Key(
        [mod],
        "s",
        lazy.layout.toggle_split(),
        desc="Toggle column split/stack",
    ),
    # window
    Key([mod], "f", lazy.window.toggle_fullscreen(), desc="Toggle fullscreen"),
    Key([mod], "t", lazy.window.toggle_floating(), desc="Toggle floating"),
    Key([mod], "q", lazy.window.kill(), desc="Close window"),
    # misc
    Key([mod], "Return", lazy.spawn(terminal), desc="Launch terminal"),
    Key([mod], "b", lazy.spawn(browser), desc="Launch browser"),
    Key([mod], "Tab", lazy.next_layout(), desc="Next layout"),
    Key(
        [mod, "control"],
        "b",
        lazy.toggle_menu_bar(),
        desc="Hide the bar to reach the macOS menu bar, or show it",
    ),
    Key([mod, "control"], "r", lazy.reload_config(), desc="Reload config"),
    Key([mod, "shift"], "q", lazy.shutdown(), desc="Quit macintile"),
    # every key above, to look up or pick
    Key(
        [mod],
        "slash",
        lazy.show_popup(Keys(), POPUP, at="bot_right", margin=30),
        desc="Show the keys",
    ),
]

# Groups 1-6 live on the primary display, 7-0 on the second one.
# With a single display every group uses it.
groups = [Group(str(i), screen_affinity=0) for i in range(1, 7)] + [
    Group("7", screen_affinity=1),
    Group("8", screen_affinity=1),
    Group("9", screen_affinity=1),
    Group("0", label="10", screen_affinity=1),
]

for g in groups:
    keys += [
        Key(
            [mod],
            g.name,
            lazy.group[g.name].toscreen(),
            desc=f"Go to group {g.label}",
        ),
        Key(
            [mod, "control"],
            g.name,
            lazy.window.togroup(g.name, switch_group=True),
            desc=f"Move window to group {g.label}",
        ),
    ]

layouts = [
    Columns(margin=3),
    MonadTall(margin=3),
    Floating(),
]

# Windows matching any of these start floating.
float_rules = [
    Match(app="System Settings"),
    Match(app="Calculator"),
    Match(app="Archive Utility"),
]

# Switching to an empty group: True clicks its desktop, so Finder takes
# focus there (and new windows open on that display); needs desktop items
# shown (Desktop & Dock > Show Items: On Desktop). False: macintile takes
# the keyboard and the last app stays in front, as on an empty Space.
click_desktop_on_empty_group = False
