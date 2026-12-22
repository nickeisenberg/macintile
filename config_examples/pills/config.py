"""Pills: a see-through bar with the widgets in floating rounded pills, and
terminal-style popups to match.

The bar takes the place of the macOS menu bar: set System Settings >
Control Center > "Automatically hide and show the menu bar" to Always.
mod+ctrl+b hides the bar, to reach the menu bar, and shows it again.

Copy this file to ~/.config/macintile/config.py, or try it with
`macintile -c <this file> run`.
"""

import os

from macintile import bar, widget
from macintile.config import Group, Key, Match, Screen
from macintile.decoration import Pill
from macintile.layout import Columns, Floating, MonadTall
from macintile.lazy import lazy
from macintile.popup import Keys
from macintile.popupstyle import TerminalStyle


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
BG, FG, DIM, ACCENT, PINK = (
    "#1a1b26",
    "#c0caf5",
    "#565f89",
    "#7aa2f7",
    "#f7768e",
)

POPUP = TerminalStyle(
    background=BG, foreground=FG, dim=DIM, highlight="#283457", border=ACCENT
)
SOLO = Pill(color=BG, radius=10, margin_y=4)  # a pill around one widget
RIGHT = Pill(color=BG, radius=10, margin_y=4, group=True)  # one, many widgets


def make_bar():
    widgets = [
        widget.AppleLogo(fontsize=15, popup=POPUP, decorations=[SOLO]),
        widget.Spacer(length=4),
        widget.GroupBox(
            active=FG,
            inactive=DIM,
            highlight_method="text",
            this_current_screen_border=PINK,
            this_screen_border=ACCENT,
            other_screen_border=DIM,
            spacing=8,
            decorations=[SOLO],
        ),
        widget.Spacer(length=4),
        widget.CurrentLayout(foreground=ACCENT, decorations=[SOLO]),
        widget.WindowName(fmt="{app}: {name}", foreground=DIM),
        widget.Spacer(),
        widget.Wlan(
            format="wifi {percent:2.0%}", popup=POPUP, decorations=[RIGHT]
        ),
        widget.Volume(popup=POPUP, decorations=[RIGHT]),
        widget.Battery(
            format="bat {percent:2.0%}", popup=POPUP, decorations=[RIGHT]
        ),
        widget.ControlCenter(popup=POPUP, decorations=[RIGHT]),
        widget.Spacer(length=4),
        widget.Clock(
            format="%a %d %b  %H:%M", foreground=ACCENT, decorations=[SOLO]
        ),
    ]
    return bar.Bar(widgets, 30, background="#00000000")  # see-through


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
