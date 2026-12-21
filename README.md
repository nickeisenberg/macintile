# macintile

A minimal tiling window manager heavily inspired by `qtile` for macOS,
configured in Python. If you know qtile, the config will look familiar: `Key`,
`Group`, `Match`, etc.

- **Layouts**: Columns, MonadTall and Floating, after qtile's.
- **Automatic tiling**: new windows tile by themselves; dialogs,
  fixed-size windows and any your `float_rules` name float.
- **Groups** instead of Spaces, each pinned to a monitor if you like
  (1-6 on the main one, 7-0 on the second).
- **A screen indicator** in each monitor's menu bar:
  `1 (2) 3 4 5 6  columns`; or **a bar** like qtile's, with widgets,
  that can take the place of a hidden menu bar.
- **Global hotkeys**, configured in Python, that the focused app never
  sees.
- **Safe to quit**: every hidden window comes back on screen.
- **Light to install**: `pip install macintile`, which brings only
  pyobjc, and one Accessibility permission; no SIP changes, no Homebrew.

Contents: [Getting started](#getting-started) ·
[Configuration](#configuration) ·
[The screen indicator](#the-screen-indicator) · [The bar](#the-bar) ·
[Limitations](#limitations) · [Development](#development)

## Getting started

### Install

```bash
pip install macintile                     # from PyPI
pip install -e ".[dev]"                   # from a clone, to work on it
```

Python 3.10 or newer. Dependencies: `pyobjc-framework-Cocoa`, `-Quartz`
and `-ApplicationServices`.

### Running

There are two ways to run macintile:

- **In a terminal**, with `macintile run`: it runs while that terminal
  is open and stops with it. Good for trying it out, or for watching its
  log while you change your config.
- **As a login service**, with `macintile service enable`: macOS starts
  it in the background every time you log in, and again if it crashes.
  No terminal needs to stay open. This is the way to use it every day.

Both need the Accessibility permission (below), and both read the same
config and write the same log.

#### Permission

macintile moves other apps' windows and listens to the keyboard through
the Accessibility API, so the app that starts it needs the
Accessibility permission: System Settings → Privacy & Security →
Accessibility. Which app that is depends on how you run it:

- **In a terminal**: the **terminal** app (Alacritty, Ghostty, iTerm,
  ...). Under tmux it is still the terminal that runs tmux; after
  granting, quit the terminal and `tmux kill-server`, as old sessions
  keep the old permission. A terminal opened through an AppleScript
  wrapper app shows up in the list as **applet**: that is the wrapper,
  and the one to turn on.
- **As a login service**: **Macintile**. macOS asks the first time the
  service starts.

`macintile check` tells you whether the permission is granted: to the
terminal you run it in, or, if macintile is already running, that it has
it.

#### In a terminal

```bash
macintile run              # run in this terminal; ctrl-c quits
macintile run --verbose    # with debug messages
macintile check            # permission, config, log file, login service
macintile --version
```

It quits on ctrl-c, `alt+shift+q` or Quit in the menu bar, and puts
every hidden window back on screen. It also writes down which group each
window was in (`~/.local/state/macintile/groups.json`), so when it starts
again, windows whose apps kept running go back to their groups.

#### As a login service

```bash
macintile service enable    # start now, and at every login
macintile service status    # enabled? running? which version, and is it out of date?
macintile service restart   # restart it, e.g. after an update
macintile service disable   # stop it, and no longer start it at login
```

`service enable` builds a small app, `~/Applications/Macintile.app`, and
a LaunchAgent, `~/Library/LaunchAgents/local.macintile.plist`, that tells
macOS to start it at login, and again after a crash (not after you quit
it). Grant Accessibility to **Macintile** when macOS asks; it starts
within 10 seconds.

- The app is a small compiled launcher (needs `swiftc`, from the Xcode
  Command Line Tools) that runs `python -m macintile run` from the Python
  `service enable` was run with, as its child. So the permission belongs
  to Macintile, not to Python or your terminal.
- What it runs is written to `~/.local/state/macintile/command`, not into
  the app: enabling again (another venv, `--config` another file) leaves
  the app unchanged, and macOS keeps its permission. The app is only
  rebuilt when its launcher changes, and then asks for the permission
  again.
- Only one macintile runs at a time. If you `macintile run` in a terminal
  while the service runs, the new one says so and exits.
- To update: `pip install -U macintile && macintile service restart`.
- `service restart` keeps your windows in their groups, as any quit
  does. After a crash, macOS starts macintile again, and windows the
  crashed one had hidden come back on screen, but in the groups shown on
  their displays: a crash leaves no time to write the groups down.

#### Config and log files

The first time macintile runs without a config file, it writes
[the default one](src/macintile/default_config.py) to
`~/.config/macintile/config.py` (or under `$XDG_CONFIG_HOME`) for you to
edit; delete it to get the default back. `--config PATH` (before the
command: `macintile --config PATH run`) uses another file, which must
exist.

It logs to `~/.local/state/macintile/macintile.log` (under
`$XDG_STATE_HOME`), rotated at 1 MB with 3 old files kept, and, run in a
terminal, to the terminal too; `--log-file PATH` puts it elsewhere.

### macOS settings

Two settings help:

- **Use one Space per display.** macintile only sees windows on the
  current Space.
- **Turn off "Displays have separate Spaces"** (Desktop & Dock, needs a
  log out) with two monitors: hidden windows are parked at a screen's
  corner, which is more reliable when displays share one Space.

With `click_desktop_on_empty_group = True`, also keep **desktop items
shown** (Desktop & Dock → Show Items: On Desktop). With them hidden,
clicking the desktop doesn't activate Finder, yours or macintile's
click alike, and an empty group keeps the last app in front.

## Configuration

`~/.config/macintile/config.py` (or `$XDG_CONFIG_HOME/macintile/`) is
plain Python. It is read at start, and `mod+ctrl+r`
(`lazy.reload_config()`, or Reload in the menu bar) applies all of it
again, as in qtile: keys, float rules, groups and layouts. Windows stay
in the group of the same name; windows of a group you removed join the
group shown on their screen. With an error in the config, the old one is
kept, and a notification says what is wrong; at start, macintile uses the
default config until you fix yours and reload. A config can import its
own helper modules from the same folder; a reload reads them again too.

Start from [the default config](src/macintile/default_config.py), which
macintile writes for you on first run: it sets up the
[default keys](#default-keys), groups 1-6 on the main display and 7-0 on
the second, the Columns, MonadTall and Floating layouts, a few float
rules, and the screen indicator with its options written out.

What a config sets:

| Name | Default | |
| --- | --- | --- |
| `keys` | none | a list of `Key` |
| `groups` | `"1"` … `"9"` | a list of `Group` |
| `layouts` | `[Columns()]` | each group gets its own copy of every layout |
| `float_rules` | none | a list of `Match`; matching windows start floating |
| `screen_indicator` | `ScreenIndicator()` | how the [screen indicator](#the-screen-indicator) looks; `None`: none |
| `screens` | none | a list of `Screen(top=bar.Bar(...))` (or `bottom=`), one per display: [the bar](#the-bar) |
| `widget_defaults` | none | options every widget takes unless it sets its own: `font`, `fontsize`, `foreground`, `background`, `padding` |
| `click_desktop_on_empty_group` | `False` | switching to an empty group clicks its desktop, so Finder takes focus there and new windows open on that display; needs desktop items shown (Desktop & Dock → Show Items: On Desktop). `False`: macintile takes the keyboard (typing goes nowhere) and the last app stays in front, as on an empty Space |

### Default keys

`mod` is alt (`mod1`), as in qtile.

| Keys | Does |
| --- | --- |
| `ctrl+h/j/k/l` | focus left / down / up / right |
| `mod+ctrl+h/j/k/l` | move the window left / down / up / right |
| `mod+shift+h/j/k/l` | grow the window left / down / up / right |
| `mod+n` | reset sizes |
| `mod+s` | toggle the column between split and stacked |
| `mod+f` | toggle fullscreen (fills the screen; not a macOS fullscreen Space) |
| `mod+t` | toggle floating |
| `mod+q` | close the window |
| `mod+1`…`mod+0` | show group 1…10 |
| `mod+ctrl+1`…`0` | move the window to that group, and go there |
| `mod+Tab` | next layout (Columns → MonadTall → Floating) |
| `mod+Return` | terminal (Alacritty, else Ghostty, else Terminal) |
| `mod+b` | new browser window (Chrome, else Firefox, else Safari) |
| `mod+ctrl+r` | reload the config |
| `mod+shift+q` | quit macintile |

`ctrl+h/j/k/l` are taken from every app while macintile runs (ctrl-l no
longer clears a terminal, for one); bind something else if that bothers
you.

### Keys

`Key(modifiers, key, *commands, desc="")`. Modifiers: `mod1` / `alt` /
`option`, `mod4` / `cmd` / `super`, `control` / `ctrl`, `shift`. Keys:
letters, digits, `Return`, `Tab`, `space`, `Escape`, `BackSpace`,
`F1`-`F12`, the arrows, and punctuation by name (`minus`, `equal`,
`bracketleft`, `semicolon`, `comma`, `period`, `slash`, `grave`, ...).
Key codes follow the US layout.

### Commands

A command is a `lazy` call, or any function that takes the window
manager.

| Command | Does |
| --- | --- |
| `lazy.layout.<cmd>()` | a command of the current layout (below) |
| `lazy.window.kill()` | close the focused window |
| `lazy.window.toggle_floating()`, `.toggle_fullscreen()` | |
| `lazy.window.togroup("3", switch_group=False)` | move it to group 3 |
| `lazy.window.bring_to_front()` | |
| `lazy.group["3"].toscreen()` | show group 3 (on its pinned screen, if any) |
| `lazy.group.next_layout()`, `.prev_layout()` | the same as `lazy.next_layout()` |
| `lazy.screen.next_group()`, `.prev_group()` | cycle the groups that belong on this screen |
| `lazy.spawn("cmd")` | run a shell command (`open -a App` for apps) |
| `lazy.open_menu_bar_item("App", item=None)` | open an app's menu bar menu; `item`: which of its icons, by identifier (see [the bar](#the-bar)) |
| `lazy.open_apple_menu()` | open the Apple menu (from a click in the bar, under the clicked widget) |
| `lazy.open_settings(page="")` | open System Settings at a page: `"wifi"`, `"bluetooth"`, `"sound"`, `"displays"`, `"focus"`, `"battery"`, `"control_center"`; `""` the app |
| `lazy.toggle_menu_bar()` | hide the bars, to reach the system menu bar there; again to show them |
| `lazy.next_layout()`, `lazy.prev_layout()` | |
| `lazy.focus_screen(1)`, `lazy.next_screen()`, `lazy.prev_screen()` | |
| `lazy.reload_config()`, `lazy.retile()`, `lazy.shutdown()` | |
| `lazy.restart()` | restart macintile in place, code and config, like `macintile service restart`; the same groups stay shown and the same window focused; with a broken config it keeps running and shows a notification |
| `lazy.function(fn, *args)` | `fn(wm, *args)`; `wm` has qtile's `groups_map`, `current_group`, `current_window`, `screens`, ... |

### Groups

`Group(name, label=None, screen_affinity=None, layout=None,
matches=[])`. `screen_affinity` pins the group to a display: 0 is the
main one (with the menu bar), then the others left to right. A pinned
group always shows on its display; with that display unplugged it uses
the current one. `layout` names the layout it starts with (`"columns"`).

`matches` sends an app's windows to the group, like qtile's: a new
window matching any of its `Match`es (see [float rules](#float-rules))
opens there, whichever group you are on; with several groups matching,
the first one wins. If the group isn't shown, the window is hidden with
it, and shows when you go there (an app that takes focus as it opens
takes you there). macintile starting puts matched windows back in their
group, too.

```python
groups = [
    Group("1", screen_affinity=0),
    Group("9", screen_affinity=1, matches=[Match(app="Slack")]),
    Group(
        "0",
        label="10",
        screen_affinity=1,
        matches=[Match(app="Spotify"), Match(app="Mail")],
    ),
]
```

To find an app's name: it is the name in the Applications folder without
`.app` ("Microsoft Outlook"), not always the one in the menu bar
("Outlook"). `macintile run --verbose` logs every window it picks up, as
`managing <Window Microsoft Outlook: 'Inbox'> in group 1`. A bundle ID
never changes with the app's name or your language: `osascript -e 'id of
app "Microsoft Outlook"'` prints it, for `Match(bundle_id=...)`.

### Layouts

A layout's options are typed keyword arguments, so an editor or type
checker (pyright, mypy) reading the config completes them and flags a
misspelled option or a wrong type. A misspelled one also fails the config
when it loads.

**`Columns`**: the screen is split into columns, each showing its
windows split vertically, or stacked (one at a time).

```
split (default)                 right column stacked (alt+s)
┌─────────────┬─────────────┐   ┌─────────────┬─────────────┐
│             │      B      │   │             │             │
│             ├─────────────┤   │             │             │
│      A      │      C      │   │      A      │      B      │
│             ├─────────────┤   │             │ (C, D under)│
│             │      D      │   │             │             │
└─────────────┴─────────────┘   └─────────────┴─────────────┘
```

| Option | Default | |
| --- | --- | --- |
| `margin` | `0` | gap around each window: a number or `[top, right, bottom, left]` |
| `margin_on_single` | `margin` | the gap when there's one window |
| `num_columns` | `2` | columns new windows open until there are this many |
| `split` | `True` | new columns split (else stacked) |
| `grow_amount` | `10` | step for `grow_*` |
| `insert_position` | `0` | new windows go above (0) or below (1) the current one |
| `fair` | `False` | new windows go to the column with the fewest |
| `align` | `Columns._right` | side new columns open on |
| `initial_ratio` | `1` | first column : second column |
| `wrap_focus_columns`, `_rows`, `_stacks` | `True` | focus wraps around |
| `border_width` | `2` | the focused window's border; `0` for none |
| `border_focus` | `"#881111"` | its colour: `"#rrggbb"`, `"#rgb"` or `"#rrggbbaa"` |
| `border_radius` | `None` | its corner radius; `None`: each window's own (macOS rounds each app's windows differently) |

Commands: `left`, `right`, `up`, `down`, `next`, `previous`,
`shuffle_left` / `_right` / `_up` / `_down`, `grow_left` / `_right` /
`_up` / `_down`, `normalize`, `reset`, `toggle_split`,
`swap_column_left` / `_right`.

The border is drawn over the focused window's edge, not around it, so it
never covers a neighbour or the gap between windows. Windows in front of
the focused one cover it, as they would the window. Only the focused
window has one: qtile's `border_normal` and the other border options are
accepted, so a qtile config loads, but not drawn.

**`MonadTall`**: one main window on one side, the rest stacked in a
column on the other, like qtile's (and xmonad's Tall).

```
┌──────────────────┬──────────┐
│                  │    B     │
│                  ├──────────┤
│       main       │    C     │
│                  ├──────────┤
│                  │    D     │
└──────────────────┴──────────┘
   ratio (0.6 here)
```

| Option | Default | |
| --- | --- | --- |
| `margin` | `0` | gap around each window |
| `single_margin` | `margin` | the gap when there's one window |
| `ratio` | `0.5` | the main window's share of the width |
| `min_ratio`, `max_ratio` | `0.25`, `0.75` | how far `ratio` may go |
| `change_ratio` | `0.05` | step for `grow_main` / `shrink_main` |
| `change_size` | `20` | step, in points, for `grow` / `shrink` of a secondary window |
| `min_secondary_size` | `85` | smallest height of a secondary window, in points |
| `align` | `MonadTall._left` | side of the main window |
| `new_client_position` | `"after_current"` | or `"before_current"`, `"top"` (becomes main), `"bottom"` |
| `border_width`, `border_focus`, `border_radius` | `2`, `"#ff0000"`, `None` | as for Columns |

Commands: qtile's `left`, `right`, `up`, `down`, `next`, `previous`,
`shuffle_up` / `_down`, `swap_left` / `_right`, `swap_main`, `flip`,
`grow`, `shrink`, `grow_main`, `shrink_main`, `set_ratio`, `maximize`,
`normalize`, `reset`; and Columns' `shuffle_left` / `_right` and
`grow_left` / `_right` / `_up` / `_down`, so the same keys work in both.

**`Floating`**: windows stay where they are.

```
┌─────────────────────────────┐
│  ┌────────┐                 │
│  │   A  ┌─┴─────────┐       │
│  └──────┤     B     │       │
│         └───────────┘  ┌──┐ │
│                        │C │ │
│                        └──┘ │
└─────────────────────────────┘
```

It takes the same border
options (defaults `1`, `"#0000ff"`, `None`), and they also give the border
of floating windows in any group that has a `Floating` layout, like
qtile's floating layout.

### Float rules

`Match(app=None, bundle_id=None, title=None, func=None)`: strings match
exactly, compiled regexes with `search`, `func(window)` returns a bool.
Every given field must match.

## The screen indicator

```
1 [2] 3 4 5 6  columns          (on the main display, which has focus)
(7) 8 9 10  floating            (on the second one)
```

Each display's menu bar shows its own screen: every group that belongs
there, the one it shows in `( )` (in `[ ]` on the screen that has
focus), then that group's layout. Groups that
hold windows are black, empty ones white. Its menu has Retile, Reload
config and Quit.

`screen_indicator` in the config changes how it looks:

```python
from macintile.config import ScreenIndicator

screen_indicator = ScreenIndicator(current="[{}]", hide_empty=True)
```

| Option | Default | |
| --- | --- | --- |
| `current` | `"({})"` | the group on the screen; `{}` is its label |
| `focused` | `"[{}]"` | the group on the focused screen, so you can tell which one has focus (with more than one display) |
| `other` | `"{}"` | the other groups |
| `separator` | `" "` | between groups |
| `hide_empty` | `False` | leave out groups with no windows (never the one on the screen) |
| `show_layout` | `True` | show the screen's layout |
| `layout_format` | `"  {}"` | the layout name |
| `active` | `"#000000"` | colour of groups with windows: `"#rrggbb"`, `"#rgb"` or `"#rrggbbaa"` |
| `inactive` | `"#ffffff"` | colour of empty groups |
| `layout_color` | `"#ffffff"` | colour of the layout name |
| `focused_color` | `None` | colour of the focused screen's group; `None`: as the other groups |

`screen_indicator = None` leaves it out of the menu bar (the keys still
work; Retile, Reload and Quit are then only on keys). Like a layout's, a
misspelled option or a bad colour fails the config when it loads.

macOS draws a menu bar item the same on every display, so the item itself
only holds the menu and keeps room free; a small click-through window over
that room on each display draws that display's text. With one display, or
"Displays have separate Spaces" off (one menu bar for all), the item shows
every screen's part itself, joined by `│`. A menu bar that auto-hides
shows no indicator: use [the bar](#the-bar) instead.

## The bar

```
1 [2] 3 4 5  columns  Terminal: ~/src      ▐notch▌      Sun 13 Dec 20:23
```

A bar along the top (or bottom) of a display, drawn by macintile, with
widgets, as in qtile. It is off unless the config sets `screens`:

```python
from macintile import bar, widget
from macintile.config import Screen

widget_defaults = dict(font="Menlo", fontsize=13, foreground="#c8c8d0")


def make_bar():
    return bar.Bar(
        [
            widget.GroupBox(),
            widget.CurrentLayout(),
            widget.WindowName(),
            widget.Spacer(),
            widget.Wlan(),
            widget.Clock(format="%a %d %b %H:%M"),
        ],
        24,
        background="#1f1f28",
    )


screens = [Screen(top=make_bar()), Screen(top=make_bar())]
```

`screens[0]` is the main display, the others follow left to right; a
display without an entry (or with `Screen()`) has no bar. Each bar shows
its own display's groups, layout and window.

**Where it goes.** macOS has no way to replace its menu bar, but it can
hide it: System Settings → Control Center → "Automatically hide and show
the menu bar": **Always**. The bar then takes the menu bar's place at the
top of each display, over the menu bar, which stays out of sight there
(the bar is at least the menu bar's height, so none of it shows below).
To reach the menu bar, bind `lazy.toggle_menu_bar()`: it hides the bars
until pressed again, and the pointer at the top brings the menu bar
down. With the menu bar showing, the bar sits just below it. Either way
windows tile below the bar. macintile notices the setting change within
a second.

**Wallpaper.** `Screen(wallpaper="~/Pictures/pic.jpg")` sets the
display's desktop picture as the config loads (and reloads), so a config
can switch it along with the bar; `wallpaper_mode` is how it fills the
display, as in System Settings: `"fill"` (the default: cropped to cover
it), `"fit"`, `"stretch"` or `"center"`. macOS keeps a picture per
Space: it is set on the Space each display shows.

**At the bottom.** `Screen(bottom=bar.Bar(...))` puts a bar along the
bottom of the display instead, just above the Dock (as wide as the room
the Dock leaves), with windows tiling above it; a screen can have both
`top` and `bottom`. The menu bar and the notch don't affect a bottom
bar. Its menus and popups open above it.

**The camera notch.** On a MacBook display with a notch, and the menu bar
hidden, the bar fills the strip beside the notch, at its height (not the
bar's `size`; or the menu bar's, if taller), and its widgets split around it: those before the first
`Spacer()` go left of the notch, the rest to the right end. The strip is
room windows never get anyway, so the bar costs that display nothing.

**Clicks.** The bar takes clicks without taking focus. Clicking a group
shows it; clicking the layout name switches layout (right click: back).
Any widget's `mouse_callbacks={"Button1": lazy.spawn("...")}` (Button1
left, Button2 middle, Button3 right) runs a command instead.

**Apps that live in the menu bar.** With the menu bar hidden, an app
that has only a menu bar icon is still in reach:
`lazy.open_menu_bar_item("SomeApp")` (its name, executable name or
bundle id) opens that icon's menu, and from a click in the bar it opens
under the clicked widget: macintile reads a standard menu through
Accessibility and shows it there, pressing the item you pick in the
app's own menu; an app that opens a panel instead has its panel moved
there, and a second click closes it. An app with several icons takes
`item`, the icon's identifier. Give it to any widget:

```python
widget.TextBox(
    "SomeApp",
    mouse_callbacks={"Button1": lazy.open_menu_bar_item("SomeApp")},
)
```

**Your own status.** `GenPollText` shows what a function of yours
returns, in colour with `Text`:

```python
from macintile.widget import Text


def tunnel():
    up = my_check()  # anything: a command's output, a file, ...
    return Text("tunnel", color="#7ec27e" if up else "#c25670")


widget.GenPollText(tunnel, update_interval=5)
```

For a VPN, `VPN` does that check for you, and a click can open the VPN
client's menu bar item:

```python
widget.VPN(mouse_callbacks={"Button1": lazy.open_menu_bar_item("SomeVPN")})
```

**Pictures.** `Image` draws a picture: an image file (`filename`, as
qtile's `Image`), an app's own colour icon (`app`, by name, bundle id or
.app path) or an SF Symbol (`symbol`, in `foreground`). With
`mouse_callbacks` it is a button, e.g. a quick-launch bar:

```python
widget.Image(
    app="Safari",
    size=20,
    mouse_callbacks={"Button1": lazy.spawn("open -a Safari")},
)
widget.Image("~/.config/macintile/assets/start.png")
widget.Image(symbol="wifi", foreground="#5a6fbf")
```

**Labels.** Wherever a widget shows something (`Battery`'s `*_char`
and `icons`, `Volume`'s `mute_message`, `VPN`'s `text`, a `TextBox`,
...), it takes a `Label`: a string, a `Text` (text in its own colours)
or a `Picture` (an image file). A widget's `format` says what is shown
and in what order; each field shows its own option, text or picture,
right where the field is:

```python
from macintile.widget import Picture, Text

plug = Picture("~/icons/plug.png", size=20)
battery = Picture("~/icons/battery.png", size=20)
widget.Battery(  # the plug on power, the battery off it
    format="{char}",
    charge_char=plug,
    full_char=plug,
    not_charging_char=plug,
    discharge_char=battery,
)
widget.Battery(format="{char} {percent:2.0%}", discharge_char=battery)
widget.Volume(
    format="{icon}",
    icons=[Picture("~/icons/speaker.png")],
    mute_message=Picture("~/icons/speaker-muted.png"),
)
widget.VPN(text=Picture("~/icons/lock.png"))  # faded while off
widget.VPN(
    text=Text("VPN", color="#7ec27e"),
    disconnected_text=Text("VPN", color="#c25670"),
)
widget.AppleLogo([Picture("~/icons/flag.png"), " Start"])
```

`Picture(path, size=None, alpha=1.0, pixelated=False)`: `path` an image
file (`~` allowed; a relative one is from the config's folder), `size` in
points, square (None: a bit taller than the text), `alpha` how opaque,
0..1, `pixelated` scaled without smoothing (pixel art stays sharp). Three
more pictures go wherever a `Picture` does: `AppIcon("Safari")` (an app's
icon: its name, bundle id or .app path), `FileIcon("~/notes.txt")` (the
icon Finder shows for a file or folder) and `Symbol("wifi",
color="#000")` (an SF Symbol). A config reload reads changed pictures
again. A field
that may hold a `Text` or a `Picture` takes no format spec
(`{char:>3}`), and fails the config if given one. An empty string
shows nothing.

| Widget | |
| --- | --- |
| `GroupBox` | the groups; groups with windows in `active`, empty ones in `inactive`; the shown one highlighted in `this_current_screen_border` (its screen has focus) or `this_screen_border`, one shown on another screen in `other_screen_border`; `highlight_method="block"` (fill) or `"text"`; `block_highlight_text_color`; `visible_groups` (names; default: the groups that belong on this display); `hide_unused`; `spacing` |
| `CurrentLayout` | the layout's name; `fmt="{}"` |
| `WindowName` | the focused window's title, cut short to fit the free room; `fmt` with `{name}` and `{app}`; `empty_text`; `for_current_screen` |
| `Clock` | `format` for `strftime`, default `"%H:%M"` |
| `Spacer` | free room (`length=None`), or `length` points |
| `Sep` | a vertical line: `linewidth` (1), `size_percent` of the bar's height (80), `padding` either side (2), in `foreground` |
| `TextBox` | fixed text: a `Label` or a list of them |
| `Image` | a picture, `size` points square (default: `fontsize` × 1.25): `filename` (png, icns, pdf, svg, ...; `~` expanded), `app` (an app's icon: its name, bundle id or .app path) or `symbol` (an SF Symbol's name, drawn in `foreground`); one that can't be found draws nothing and is logged. Give it `mouse_callbacks` to make it a button |
| `GenPollText` | what `func()` returns, every `update_interval` seconds: a string, a `Text("...", color=..., background=...)`, a list of them, or None; `func` runs in a thread, so a slow one doesn't hold macintile up; an error shows `!` |
| `Menu` | a button that opens a menu of your own (see [Menus](#menus)): `text` (a `Label` or a list of them), `entries` (its lines) |
| `AppleLogo` | the Apple logo (`text`, default U+F8FF; a `Label` or a list of them); a click opens the Apple menu under it: a `Menu` of `AppleMenu()`. A Start button: `AppleLogo([Picture("flag.png"), " Start"])`, one widget, so the menu opens under all of it |
| `AppMenu` | the front app's menus, as the macOS menu bar shows them: its name in bold, then File, Edit, View, ... (the Apple menu is `AppleLogo`'s); any app works. A click on a title opens that menu under it, in the widget's `popup` style, and the item picked does what it does in the app. `show_app_name=False` leaves the name out; `spacing` (7) is the room around each title. On an empty group it shows nothing (the last app's menus would act on its windows hidden in another group); with `click_desktop_on_empty_group`, Finder's. An app with many menus can push the widgets after it off the bar |
| `Wlan` | the Wi-Fi signal: `format` with `{percent}` (0..1, e.g. `"{percent:2.0%}"`), `{rssi}` (dBm), `{essid}` (the network's name, which macOS gives only with Location Services permission, else empty) and `{icon}` (one of `icons` by the signal, see below); `disconnected_message`, `off_message` (`Label`s); `interface`; a click opens its own menu: Wi-Fi on/off, the network, signal, IP address and router, Wi-Fi Settings… (to join another network) |
| `Volume` | the output volume: `format` with `{percent}` (0..1) and `{icon}` (one of `icons` by the volume), `mute_message` (a `Label`) while muted; a click opens its own menu: a volume slider, mute, the outputs to play through, Sound Settings… |
| `Battery` | the battery: `format` with `{char}` (`charge_char` `^`, `discharge_char` `V`, `full_char` `=`, `not_charging_char` `*`), `{percent}` (0..1), `{icon}` (one of `icons` by the charge), `{hour}` and `{min}` (to empty, or to full while charging); the `*_char` are `Label`s: `charge_char` while charging, `discharge_char` on battery, `full_char` full on power, `not_charging_char` on power but not charging (held, e.g. at 80%); a click opens its own menu: the charge, the power source, the time left, Battery Settings… |
| `ControlCenter` | `text` (default `☰`); a click opens a menu of System Settings pages: Wi-Fi, Bluetooth, Sound, Displays, Focus, Battery, Control Center |
| `VPN` | whether a VPN is connected, every `update_interval` seconds (5), checked in a thread: `text` (a `Label`, default `Text("VPN", color="#7ec27e")`) when it is, `disconnected_text` when not (default: `text`, faded). Connected: a VPN registered with the system (System Settings → VPN, apps' Network Extension VPNs) is Connected, or else a tunnel a client makes itself (OpenVPN, openconnect, wireguard-go, ...) is: a `utunN` that is UP, has an IPv4 address and carries IPv4 traffic (the default route, or a network route for a split tunnel); one left behind after a disconnect is off. `service` (a registered VPN's name): only it counts; `interface` (e.g. `"utun4"`): only that tunnel; `exclude`: interface or service names never to count. On or off only (no connecting or login states); with several VPNs up, pick one with `service`, `interface` or `exclude`; a firewall kill switch is not seen. Give it `mouse_callbacks` to open your VPN client |

`Wlan`, `Volume` and `Battery` take `icons`, a list of `Label`s lowest
level first, for `{icon}`: 0..100% is cut into as many equal slices as
there are icons (4 icons: below 25%, below 50%, below 75%, the rest), or
where `thresholds` says each but the first starts, one fewer than
`icons` (`icons=[low, ok], thresholds=[0.1]`: `low` below 10%). Off,
disconnected and muted keep their own messages, charging its `{char}`:

```python
widget.Battery(
    format="{icon}", icons=["\uf244", "\uf243", "\uf242", "\uf241", "\uf240"]
)
widget.Volume(
    format="{icon} {percent:2.0%}", icons=["🔈", "🔉", "🔊"], mute_message="🔇"
)
widget.Battery(  # a red warning below 10%, a picture above
    format="{icon}",
    icons=[Text("low", color="#ff0000"), Picture("~/icons/battery.png")],
    thresholds=[0.1],
)
```

Every widget also takes `font`, `fontsize`, `foreground`, `background`,
`padding` and `popup`, falling back to `widget_defaults`. A misspelled
option or a bad colour fails the config when it loads.

### The app's menus

`AppMenu` puts the front app's menus in the bar, as the macOS menu bar
shows them, so with the menu bar hidden they are still a click away.
After `AppleLogo`, it reads like the classic Mac bar:

```python
from macintile.popupstyle import RetroStyle

widget_defaults = dict(foreground="#000000")  # black on the white bar
mac = RetroStyle(theme="mac")

bar.Bar(
    [
        widget.AppleLogo(popup=mac),
        widget.AppMenu(popup=mac),  # Finder  File  Edit  View  Go  Help
        widget.GroupBox(  # the current group inverted, white on black
            active="#000000",
            this_current_screen_border="#000000",
            block_highlight_text_color="#ffffff",
        ),
        widget.Spacer(),
        widget.Clock(format="%a %-I:%M %p"),
    ],
    24,
    background="#ffffff",
)
```

It follows the app in front, whichever it is: every app publishes its
menus the same way. A click on a title opens that menu under it, in the
widget's popup style, and the item picked does what it does in the app.

Its width changes with the app, so widgets after it (here `GroupBox`)
shift when you switch apps; put them after the `Spacer` to keep them
still. Beside a camera notch, everything before the first `Spacer` must
fit left of the notch, so an app with many menus runs out of room
sooner there.

### Popup styles

A widget's `popup` option sets how its popup menu looks: its own
(Volume, Wlan, Battery, ControlCenter), the Apple menu (AppleLogo), and
another app's menu that its click opens
(`mouse_callbacks={"Button1": lazy.open_menu_bar_item("App")}`), when
that app's menu is a standard one (an app that opens a window of its
own keeps it). Without one it is the standard macOS menu. The others
are drawn by macintile:

```python
from macintile.popupstyle import FlatStyle, RetroStyle, TerminalStyle

hacker = TerminalStyle(foreground="#33ff66", border_style="double")

widget.Volume(popup=hacker)
widget.Battery(popup=hacker.replace(foreground="#ffb000"))  # amber
widget.Wlan(popup=RetroStyle(theme="mac"))
widget.AppleLogo(popup=RetroStyle(theme="mac"))
widget.TextBox(
    "App",
    popup=hacker,
    mouse_callbacks={"Button1": lazy.open_menu_bar_item("App")},
)
widget.ControlCenter()  # the macOS menu
```

To give every widget one look, put it in `widget_defaults`
(`popup=hacker`); a widget's own `popup` wins.

| Style | Looks like | Options |
| --- | --- | --- |
| `NativeStyle` | the standard macOS menu (the default) | none |
| `TerminalStyle` | a terminal program: a box-drawn border, a block cursor, `[████░░]` sliders | `foreground`, `background`, `dim` (headings), `highlight` (the cursor), `cursor` (`"block"`, `"arrow"`, `"underline"`), `border` (its colour), `border_style` (`"single"`, `"double"`, `"rounded"`, `"heavy"`, `"ascii"`, `"none"`), `check` (the mark of a checked item, `"✓"`), `arrow` (the mark of a line that opens a submenu, `"▸"`), `bar` (a slider's filled and empty characters, `"█░"`), `slider_width` (16 cells), `padding` (cells, 1), `font` (monospaced, `"Menlo"`), `fontsize` |
| `FlatStyle` | a plain list, like dmenu or rofi: no border, the selected line filled | as `TerminalStyle` |
| `RetroStyle` | an old desktop's menus: `theme="mac"` (classic Mac OS: white, a black border and hard shadow, the selection inverted) or `theme="win95"` (grey bevels, the selection in navy) | `theme`, and to change the theme's: `foreground`, `background`, `dim`, `highlight`, `highlight_text`, `border`, `font`, `fontsize`; `icon_size` (points square of a line's icon, 16; two numbers, `(32, 16)`, for the menu and its submenus) |

Styles are frozen: `style.replace(option=...)` makes a changed copy. A
drawn popup closes on Escape, a click outside it, or a second click on
its widget; the arrow keys move and adjust sliders, Return picks. A
submenu (the Apple menu's Recent Items) opens beside its line on hover,
a click, → or Return, in the same style; ← or Escape goes back. A popup
taller than its display scrolls (the wheel, or the arrow keys).

### Menus

`widget.Menu` is a button that opens a menu of your own, in its `popup`
style. Its lines come from `macintile.popup`:

```python
from macintile.popup import (
    AppleMenu,
    Applications,
    Folder,
    Item,
    RecentFiles,
    RecentItems,
    Separator,
    Submenu,
    Windows,
)
from macintile.widget import AppIcon, Picture

widget.Menu(
    [Picture("start.png"), " Start"],
    entries=[
        Submenu("Programs", Applications(), icon=Picture("programs.png")),
        Submenu("Documents", RecentFiles()),
        Submenu("Windows", Windows()),
        Submenu("Apple", AppleMenu()),
        Separator(),
        Item(
            "Terminal",
            lazy.spawn("open -a Terminal"),
            icon=AppIcon("Terminal"),
        ),
    ],
    popup=RetroStyle(theme="win95", icon_size=(32, 16)),
)
```

- `Item(title, action=None, checked=False, icon=None)`: a line; picking
  it runs `action`, a function or a lazy command. Without one it is a
  greyed heading.
- `Submenu(title, entries, icon=None)`: a line that opens `entries`
  beside it.
- `Separator()`: a line between groups of lines.
- `icon`: a picture before the title (`Picture`, `AppIcon`, `FileIcon`,
  `Symbol`), drawn at the style's `icon_size`. Titles line up whether or
  not a line has one.

Where a list of lines goes, a function returning them may go instead:
it is called each time its menu opens, so the lines are up to date.
These ready-made ones are:

| Lines | What they list |
| --- | --- |
| `AppleMenu()` | the Apple menu (About This Mac, Sleep, ...), copied from the app in front; a line picked is pressed in the real menu |
| `Applications(*folders)` | your apps (default: /Applications, the system's, ~/Applications, together); each folder of apps a submenu, first |
| `Folder(path)` | a folder's files, its folders first, each a submenu; a file picked opens as a double-click in Finder |
| `RecentItems(kind)` | macOS's own recent `"applications"` or `"documents"`, as the Apple menu's Recent Items lists them |
| `RecentFiles(*folders, count=15, days=7)` | the files you changed lately (by any app, a terminal's too), newest first, by Spotlight (default: your home folder; hidden files, ~/Library and the insides of packages left out) |
| `Windows()` | the open windows by group; one picked is shown and focused |

Each line gets the icon Finder shows for it. `icon=` changes them: a
table, `{"folder": Picture(...), "Terminal": Picture(...), ".txt":
Picture(...), "*": Picture(...)}` (every folder; by name, an app's
without `.app`; by file type; everything else), or a function given
each path that returns a picture (None: the usual icon). A list that
can't be read shows a greyed "(Error)" line, and the error is logged; an
empty one, "(Empty)".

### A floating bar

`margin` lifts the bar off the display's edges; `radius` rounds its
ends, `border` and `border_width` outline it. Windows tile below the
bar and its margin. Beside a camera notch, the bar is two pieces, one
each side of it, thinner by the margin (the strip's height stays).

```python
bar.Bar(
    [...],
    28,
    background="#1e1e2e",
    margin=6,
    radius=14,  # half the height or more: round ends
    border="#89b4fa",
    border_width=1,
)
```

Widgets keep half the radius in from the ends, clear of the curve; their
backgrounds and decorations are cut to the bar's shape. A `border`
alone is a 1pt outline. Clicks in the margin don't reach the widgets.

The margin is see-through, as is a transparent bar between pills: with
the menu bar set to hide, it shows there when the pointer brings it
down. Set it to never show (System Settings > Control Center >
"Automatically hide and show the menu bar": Never) if that bothers you;
the bar then goes below it.

### Decorations

A widget's `decorations` option draws behind (or around) it: pills,
powerline separators, underlines, outlines. With a transparent bar
(`background="#00000000"`), pills float.

```python
from macintile.decoration import Border, Pill, Powerline, Underline

pill = Pill(color="#1a1b26", radius=10, group=True)
widget.Wlan(decorations=[pill])  # Wlan, Volume and Clock share one pill
widget.Volume(decorations=[pill])
widget.Clock(decorations=[pill])

arrow = Powerline(shape="arrow")  # from this widget's background
widget.Clock(background="#61afef", decorations=[arrow])  # to the next's

widget.Battery(decorations=[Underline(color="#8bd5ca", width=2)])
bar.Bar([...], 30, background="#00000000")
```

| Decoration | Draws | Options |
| --- | --- | --- |
| `Pill` | a rounded box behind the widget | `color`, `radius` (at most half its height: round ends), `margin_x`, `margin_y` (points in from the widget and the bar's edges), `border`, `border_width` |
| `Powerline` | a separator at the widget's `side` (`"right"`, `"left"`), from its background into its neighbour's | `shape` (`"arrow"`, `"slant"`, `"round"`), `side`, `size` (points; half the bar's height), `color` (the widget's background) |
| `Underline` | a line under the widget, over it with `position="top"` | `color`, `width`, `margin_x`, `position` |
| `Border` | an outline around the widget | `color`, `width`, `radius`, `margin_x`, `margin_y` |

Each takes `group=True`: neighbouring widgets that have the same
decoration object share one (one pill around all of them). Only widgets
that show something are decorated, so a Spacer or an empty WindowName
isn't. `Pill` and `Powerline` are drawn under the widget's own
`background`, `Underline` and `Border` over it. Like styles, decorations
are frozen (`.replace(...)`).

A new decoration subclasses `macintile.decoration.Decoration` and fills
in `draw(canvas, ctx)` (and `room(height)`, the points it needs beside
the widget, as a powerline arrow does), drawing on the same `Canvas` as
the popup styles.

On a display with a bar, the screen indicator shows nothing (the bar
shows its groups); its menu (Retile / Reload / Quit) stays. Set
`screen_indicator = None` to drop it altogether.

## Limitations

- Windows on other Spaces, and in native macOS fullscreen, are left
  alone.
- Hidden windows leave a 1px sliver in a corner of the screen.
- The border can trail a window being dragged by a frame.
- A window's own corner radius comes from a private SkyLight call; if a
  future macOS drops it, borders fall back to a radius of 10.
- Key codes assume a US keyboard layout.
- `AppMenu` shows as many menus as fit: an app with more menus than the
  room left pushes the widgets after it off the bar. It shows what an
  app publishes to Accessibility, which for a few apps may be less than
  their menu bar shows.
- The private SkyLight calls could change in a future macOS; focusing
  then falls back to the public API, which works less well across
  monitors.
- Apps can refuse to get smaller than a minimum size (Chrome stops at
  500x375). macintile learns it and gives such windows the room they need,
  but when the windows in a column can't all fit at their minimum (three
  Chrome windows on a 1080px display), they overlap evenly.

## Development

### How it works

- **Windows** are moved and sized through the Accessibility API, the
  same way Rectangle and Amethyst do it.
- **Groups.** macOS has no public API for Spaces, so a hidden group's
  windows are moved into a corner of their screen, with a 1px sliver
  left on it (as AeroSpace does), the corner chosen so they don't land on
  the other monitor.
- **Focus.** Focusing a window goes through private SkyLight calls, as
  yabai and AeroSpace do, because macOS often ignores Accessibility
  focus requests from a background process; it falls back to the public
  API. An empty group takes the keyboard off other groups' windows:
  macintile makes itself the front app. With
  `click_desktop_on_empty_group = True` it instead clicks the empty
  desktop at the screen's centre and puts the cursor back, so Finder
  takes focus and the active menu bar moves to that display. The windows
  of the group just hidden still show there for a moment, so it looks
  again every 50ms (up to 300ms) before clicking. With desktop items
  hidden, a desktop click doesn't activate Finder.
- **Apps** are followed through NSWorkspace and per-app AX observers. An
  app that never announces its launch (a bare executable such as a
  non-bundled `alacritty`) is picked up when it comes to the front, or
  by a rescan every 2 seconds.

### Code structure

| Module | Role |
| --- | --- |
| `config`, `lazy`, `keys`, `confreader`, `default_config` | the config API (`Key`, `Group`, `Match`, `lazy`), key parsing, loading the config file, the default config |
| `layout/` | `Layout` base (`base.py`), `Columns`, `MonadTall` (`xmonad.py`, as in qtile), `Floating`: pure, no OS |
| `group`, `screen`, `window` | groups, screens and managed windows at run time |
| `rules`, `status`, `geometry` | which windows tile or float, the screen indicator's text, rectangles and parking spots |
| `bar/config.py`, `bar/layout.py`, `widget/` | the bar's config (`Bar`), where it and its widgets go (notch included), the widgets (one module each, as in qtile): pure, no OS |
| `popup/`, `popupstyle/` | what a popup menu holds (`entries.py`) and the ready-made lines made as it opens (`lists.py`, which reaches `native/` only when its lines are made); how it looks: the styles, and the behaviour all drawn ones share (`Controller`): pure, no OS |
| `decoration`, `canvas`, `options` | the bar's decorations; the drawing API popups and decorations share (and `Recording`, which keeps drawing as data); the option checks of styles and decorations: pure, no OS |
| `core/manager.py`, `bar/manager.py` | `WindowManager` (as qtile's `core/manager.py`): joins the native layer to the pure modules, runs commands; `BarManager`: the bars at run time (windows, timers, clicks) |
| `core/state.py` | which group each window was in, kept across a restart (as qtile's `core/state.py`) |
| `native/` | everything that calls macOS: AX wrappers (`ax.py`), private APIs (`skylight.py`), displays, app tracking (`apps.py`), notifications (`events.py`), hotkeys and input (`input.py`), the run loop, the screen indicator (`statusbar.py`), the bar's window (`bar.py`), other apps' menu bar items (`menubaritem.py`), what the bar's Wlan, Battery, Volume and VPN read and set (`wifi.py`, `battery.py`, `volume.py`, `vpn.py`), recent apps, documents and files (`recent.py`), widgets' popup menus (`popup.py` the macOS menu, `popuppanel.py` the drawn ones), the `Canvas` drawn with AppKit (`canvas.py`), the focus border (`border.py`), start at login (`autostart.py`, `launcher.swift`) |
| `cli/` | the `macintile` command: `main.py`, `parser.py`, one module per command in `commands/` |
| `errors`, `instance`, `permission`, `paths`, `log_utils` | the error users see, one-copy-at-a-time lock, the Accessibility check, file locations, logging |
| `typings/` (repo root) | type stubs for the pyobjc names `native/` uses |

Only `core/manager.py` and `bar/manager.py` join the two: the pure modules
never import `native/`, so they can be tested without a window server.

### Tests and type checking

```bash
pip install -e ".[dev]"
pytest              # layouts, groups, config, rules; on macOS also pyobjc
ruff check && ruff format --check
pyright             # the whole project, native/ included
```

`native/` calls macOS through pyobjc, which builds its modules when the
program runs, so type checkers can't see them. `typings/` holds type
stubs for exactly the Apple names macintile uses, so pyright checks
`native/` like the rest. `tests/test_native_names.py` keeps them honest:
every Apple name `native/` uses must exist in pyobjc and be declared in
`typings/`, and every stub must exist in pyobjc. CI runs it on macOS 15 and
26, so an API missing on one of them fails there, not on your Mac.
Using a new Apple name in `native/` means adding it to `typings/`.

### Versions and releases

The version is written in one place, `pyproject.toml`. Between releases
it is the next one with `.dev0` (`0.1.0.dev0`). Run from a git checkout,
`macintile --version` (and the first log line) shows more: the commits
since the last release tag and the commit, `0.1.0.dev7+g2a75fe3`. An
install from a git URL or with `pip install .` shows the same, as of
when it was built: the build records it in the wheel. An editable
install always shows the checkout as it is now.

To release:

1. Set the version in `pyproject.toml` (`0.1.0`), and rename the
   CHANGELOG's "macintile master branch:" heading to
   "macintile 0.1.0, released <date>:" with a new empty one above it.
2. Commit, tag the commit (`git tag -a v0.1.0 -m ...`) and push both
   (`git push --follow-tags`). The tag starts the Release workflow: it
   checks that the tag matches `pyproject.toml`, builds, runs the tests
   on macOS, and only if they pass publishes to PyPI and makes a GitHub
   release.
3. Set the next development version (`0.2.0.dev0`) and commit.

CI (`.github/workflows/ci.yml`) runs ruff, the tests on Python 3.10, 3.12
and 3.13, compiles the launcher and checks the build, on macOS, for every
commit to master and every pull request.

## License

MIT; see [LICENSE](LICENSE).
