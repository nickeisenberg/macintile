# Menus and popups

Several widgets open a menu when clicked: `Volume`, `Wlan`, `Battery` and
`ControlCenter` their own, `AppleLogo` the Apple menu, `AppName` and
`AppMenu` the front app's. `widget.Menu` opens one you write. Each widget's `popup` option
sets how its menu looks.

## Popup styles

Without a `popup`, a menu is the standard macOS menu. The others are
drawn by macintile:

```python
from macintile.popupstyle import FlatStyle, RetroStyle, TerminalStyle

hacker = TerminalStyle(foreground="#33ff66", border_style="double")

widget.Volume(popup=hacker)
widget.Battery(popup=hacker.replace(foreground="#ffb000"))  # amber
widget.Wlan(popup=RetroStyle(theme="mac"))
widget.AppleLogo(popup=RetroStyle(theme="mac"))
widget.ControlCenter()  # the macOS menu
```

To give every widget one look, put it in `widget_defaults`
(`popup=hacker`); a widget's own `popup` wins.

Styles are frozen: `style.replace(option=...)` makes a changed copy. A
drawn popup closes on Escape, a click outside it, or a second click on
its widget; the arrow keys move and adjust sliders, Return picks. A
submenu (the Apple menu's Recent Items) opens beside its line on hover,
a click, → or Return, in the same style; ← or Escape goes back. A popup
taller than its display scrolls (the wheel, or the arrow keys).

## The app's menus

`AppName` and `AppMenu` put the front app's menus in the bar, as the
macOS menu bar shows them, so with the menu bar hidden they are still a
click away: `AppName` its name (its own menu: About, Settings, Hide,
Quit), `AppMenu` the rest (File, Edit, View, ...). After `AppleLogo`,
side by side, they read like the classic Mac bar:

```python
from macintile.popupstyle import RetroStyle

widget_defaults = dict(foreground="#000000")  # black on the white bar
mac = RetroStyle(theme="mac")

bar.Bar(
    [
        widget.AppleLogo(popup=mac),
        widget.AppName(popup=mac),  # Finder
        widget.AppMenu(popup=mac),  # File  Edit  View  Go  Help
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

They follow the app in front, whichever it is: every app publishes its
menus the same way. A click on a title opens that menu under it, in the
widget's popup style, and the item picked does what it does in the app.

Being two widgets, they can go apart. Mac OS 9 kept the app's name at the
right of the bar, with its icon:

```python
widget.AppName(bold=False, icon={"Finder": Picture("finder.png")})
```

`icon=True` shows each app's own icon; a table swaps in pictures of yours
for the apps it names, by their name.

`AppMenu`'s width changes with the app, so widgets after it (here `GroupBox`)
shift when you switch apps; put them after the `Spacer` to keep them
still. Beside a camera notch, everything before the first `Spacer` must
fit left of the notch, so an app with many menus runs out of room
sooner there.

## Apps that live in the menu bar

With the menu bar hidden, an app that has only a menu bar icon is still
in reach: `lazy.open_menu_bar_item("SomeApp")` (its name, executable name
or bundle id) opens that icon's menu, and from a click in the bar it opens
under the clicked widget: macintile reads a standard menu through
Accessibility and shows it there, in the widget's popup style, pressing
the item you pick in the app's own menu; an app that opens a panel instead
has its panel moved there, and a second click closes it. An app with
several icons takes `item`, the icon's identifier. Give it to any widget:

```python
widget.TextBox(
    "SomeApp",
    mouse_callbacks={"Button1": lazy.open_menu_bar_item("SomeApp")},
)
```

## Your own menus

`widget.Menu` is a button that opens a menu of your own, in its `popup`
style. Its lines come from `macintile.popup`:

```python
from macintile.popup import (
    AppleMenu,
    Applications,
    Item,
    RecentFiles,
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

Where a list of lines goes, a function returning them may go instead: it
is called each time its menu opens, so the lines are up to date.
`Applications`, `Folder`, `RecentItems`, `RecentFiles`, `Windows`, `Keys`
and `AppleMenu` are ready-made ones. Each of their lines gets the icon Finder
shows for it; `icon=` changes them. A list that can't be read shows a
greyed "(Error)" line, and the error is logged; an empty one, "(Empty)".

### A menu from a key

A menu can open from a key too: `lazy.show_popup(entries, style)`. It
opens at the pointer, or where `at` says, on the display in use, and the
same key closes it:

```python
lazy.show_popup(Windows(), POPUP)  # at the pointer
lazy.show_popup(Windows(), POPUP, at="center")  # in the middle
lazy.show_popup(Windows(), POPUP, at="top_right")  # in a corner
lazy.show_popup(Windows(), POPUP, at=(200, 100))  # from the top left
```

The corners are `"top_left"`, `"top_right"`, `"bot_left"` and
`"bot_right"`, clear of the bar and 10 points from the edges; `margin=20`
leaves more.

`Keys()` lists your hotkeys with their `desc`; picking one presses it. In
the default config `alt+/` opens it:

```python
from macintile.popup import Keys

Key(
    [mod],
    "slash",
    lazy.show_popup(Keys(), POPUP, at="center"),
    desc="Show the keys",
)
```

## Reference: popup styles

::: macintile.popupstyle.NativeStyle

::: macintile.popupstyle.TerminalStyle

::: macintile.popupstyle.FlatStyle

::: macintile.popupstyle.RetroStyle

## Reference: menu lines

::: macintile.popup.Item

::: macintile.popup.Submenu

::: macintile.popup.Separator

::: macintile.popup.Slider

::: macintile.popup.Applications

::: macintile.popup.Folder

::: macintile.popup.RecentItems

::: macintile.popup.RecentFiles

::: macintile.popup.Windows

::: macintile.popup.Keys

::: macintile.popup.AppleMenu
