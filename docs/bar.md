# The bar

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

## The app's menus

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

## Popup styles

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

## Menus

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

## A floating bar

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

## Decorations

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
