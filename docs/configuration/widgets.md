# Widgets

A widget is one thing in a [bar](bar.md): the groups, the clock, the
battery. `from macintile import widget`, then list them in the bar:
`bar.Bar([widget.GroupBox(), widget.Spacer(), widget.Clock()], 24)`.

## Options every widget takes

Every widget takes `font`, `fontsize`, `foreground`, `background`,
`padding`, `popup`, `decorations` and `mouse_callbacks` (see
[`Widget`](#macintile.widget.Widget) below). `widget_defaults` in the
config sets them for every widget; a widget's own option wins:

```python
widget_defaults = dict(font="Menlo", fontsize=13, foreground="#c8c8d0")
```

## Labels: text and pictures

Wherever a widget shows something (`Battery`'s `*_char` and `icons`,
`Volume`'s `mute_message`, `VPN`'s `text`, a `TextBox`, ...), it takes a
`Label`: a string, a `Text` (text in its own colours) or a picture. A
widget's `format` says what is shown and in what order; each field shows
its own option, text or picture, right where the field is:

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
widget.Volume(
    format="{icon}",
    icons=[Picture("~/icons/speaker.png")],
    mute_message=Picture("~/icons/speaker-muted.png"),
)
widget.VPN(
    text=Text("VPN", color="#7ec27e"),
    disconnected_text=Text("VPN", color="#c25670"),
)
widget.AppleLogo([Picture("~/icons/flag.png"), " Start"])
```

The pictures are `Picture` (an image file), `AppIcon("Safari")` (an app's
icon), `FileIcon("~/notes.txt")` (the icon Finder shows for a file) and
`Symbol("wifi")` (an SF Symbol). A config reload reads changed pictures
again. A field that may hold a `Text` or a picture takes no format spec
(`{char:>3}`), and fails the config if given one. An empty string shows
nothing.

## Icons by level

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

## Your own status

`GenPollText` shows what a function of yours returns, in colour with
`Text`:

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

## Buttons

`Image` draws a picture; with `mouse_callbacks` it is a button, e.g. a
quick-launch bar:

```python
widget.Image(
    app="Safari",
    size=20,
    mouse_callbacks={"Button1": lazy.spawn("open -a Safari")},
)
widget.Image("~/.config/macintile/assets/start.png")
widget.Image(symbol="wifi", foreground="#5a6fbf")
```

## Reference

::: macintile.widget.Widget

::: macintile.widget.AppleLogo

::: macintile.widget.AppMenu

::: macintile.widget.AppName

::: macintile.widget.Battery

::: macintile.widget.Clock

::: macintile.widget.ControlCenter

::: macintile.widget.CurrentLayout

::: macintile.widget.GenPollText

::: macintile.widget.GroupBox

::: macintile.widget.Image

::: macintile.widget.Menu

::: macintile.widget.Sep

::: macintile.widget.Spacer

::: macintile.widget.TextBox

::: macintile.widget.Volume

::: macintile.widget.VPN

::: macintile.widget.WindowName

::: macintile.widget.Wlan

## Labels and pictures

::: macintile.widget.Label

::: macintile.widget.Text

::: macintile.widget.Picture

::: macintile.widget.AppIcon

::: macintile.widget.FileIcon

::: macintile.widget.Symbol
