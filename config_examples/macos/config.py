"""macOS: a see-through bar that looks like the macOS menu bar: the Apple
menu, the front app's name and menus, then icons and the clock, each with a
standard macOS menu. The one thing added is the groups.

The bar takes the place of the macOS menu bar: set System Settings >
Control Center > "Automatically hide and show the menu bar" to Always.
mod+ctrl+b hides the bar, to reach the menu bar, and shows it again.

Copy this file to ~/.config/macintile/config.py, or try it with
`macintile -c <this file> run`.
"""

import os

from macintile import bar, widget
from macintile.config import Group, Key, Match, Screen
from macintile.layout import Columns, Floating, MonadTall
from macintile.lazy import lazy
from macintile.popup import Keys
from macintile.widget import Symbol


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
# macOS picks black or white by the wallpaper; here it is yours to pick:
# "#000000" on a light one, "#ffffff" on a dark one.
FG = "#000000"
DIM = FG + "66"  # the empty groups
SHADE = FG + "26"  # behind the group shown


def icon(name, size=16):
    """One of macOS's own icons (SF Symbols), in the bar's colour."""
    return Symbol(name, color=FG, size=size)


# No widget has a `popup`, so each opens a standard macOS menu.
POPUP = None  # the same for the menu of the keys


def make_bar():
    return bar.Bar(
        [
            widget.AppleLogo(icon("apple.logo")),
            widget.AppName(),
            widget.AppMenu(spacing=9, padding=0),
            widget.Spacer(),
            widget.GroupBox(
                active=FG,
                inactive=DIM,
                highlight_method="block",
                this_current_screen_border=SHADE,
                this_screen_border=SHADE,
                other_screen_border=SHADE,
                spacing=5,
            ),
            widget.Volume(
                format="{icon}",
                icons=[
                    icon("speaker.wave.1.fill"),
                    icon("speaker.wave.2.fill"),
                    icon("speaker.wave.3.fill"),
                ],
                mute_message=icon("speaker.slash.fill"),
            ),
            widget.Battery(
                format="{icon}",
                icons=[
                    icon("battery.0", 24),
                    icon("battery.25", 24),
                    icon("battery.50", 24),
                    icon("battery.75", 24),
                    icon("battery.100", 24),
                ],
                thresholds=[0.1, 0.35, 0.6, 0.85],
            ),
            widget.Wlan(
                format="{icon}",
                icons=[icon("wifi")],
                disconnected_message=icon("wifi.exclamationmark"),
                off_message=icon("wifi.slash"),
            ),
            widget.ControlCenter(icon("switch.2")),
            widget.Clock(format="%a %b %-d  %-I:%M %p"),
        ],
        24,
        background="#00000000",  # see-through
    )


widget_defaults = dict(fontsize=13, foreground=FG, padding=8)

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
