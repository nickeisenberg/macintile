# Screens

macintile calls each display a screen. Each shows one group at a time;
with two displays, two groups are shown at once.

`screens` in the config has a `Screen` per display: `screens[0]` is the
main display (with the menu bar), the others follow left to right. A
screen holds its [bars](bar.md) and its wallpaper; a display without an
entry gets neither.

```python
from macintile import bar
from macintile.config import Screen

screens = [
    Screen(top=bar.Bar([...], 24), wallpaper="~/Pictures/pic.jpg"),
    Screen(wallpaper="~/Pictures/other.jpg"),
]
```

## Wallpaper

`Screen(wallpaper="~/Pictures/pic.jpg")` sets the display's desktop picture
as the config loads (and reloads), so a config can switch it along with
the bar; `wallpaper_mode` is how it fills the display, as in System
Settings: `"fill"` (the default: cropped to cover it), `"fit"`,
`"stretch"` or `"center"`. macOS keeps a picture per Space: it is set on
the Space each display shows.

## The screen indicator

```
1 [2] 3 4 5 6  columns          (on the main display, which has focus)
(7) 8 9 10  floating            (on the second one)
```

Without a bar, each display's menu bar shows its own screen: every group
that belongs there, the one it shows in `( )` (in `[ ]` on the screen that
has focus), then that group's layout. Groups that hold windows are black,
empty ones white. Its menu has Retile, Reload config and Quit.

`screen_indicator` in the config changes how it looks:

```python
from macintile.config import ScreenIndicator

screen_indicator = ScreenIndicator(current="[{}]", hide_empty=True)
```

`screen_indicator = None` leaves it out of the menu bar (the keys still
work; Retile, Reload and Quit are then only on keys). On a display with a
bar, the indicator shows nothing there (the bar shows its groups); its
menu stays.

macOS draws a menu bar item the same on every display, so the item itself
only holds the menu and keeps room free; a small click-through window over
that room on each display draws that display's text. With one display, or
"Displays have separate Spaces" off (one menu bar for all), the item shows
every screen's part itself, joined by `│`. A menu bar that auto-hides
shows no indicator: use [the bar](bar.md) instead.

## Reference

::: macintile.config.Screen

::: macintile.config.ScreenIndicator
