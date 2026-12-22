# The bar

```
1 [2] 3 4 5  columns  Terminal: ~/src      ▐notch▌      Sun 13 Dec 20:23
```

A bar along the top (or bottom) of a display, drawn by macintile, with
[widgets](widgets.md), as in qtile. It is off unless the config sets
`screens`:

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

## In place of the menu bar

macOS has no way to replace its menu bar, but it can hide it: System
Settings → Control Center → "Automatically hide and show the menu bar":
**Always**. The bar then takes the menu bar's place at the top of each
display, over the menu bar, which stays out of sight there (the bar is at
least the menu bar's height, so none of it shows below). To reach the menu
bar, bind `lazy.toggle_menu_bar()`: it hides the bars until pressed again,
and the pointer at the top brings the menu bar down. With the menu bar
showing, the bar sits just below it. Either way windows tile below the
bar. macintile notices the setting change within a second.

## At the bottom

`Screen(bottom=bar.Bar(...))` puts a bar along the bottom of the display
instead, just above the Dock (as wide as the room the Dock leaves), with
windows tiling above it; a screen can have both `top` and `bottom`. The
menu bar and the notch don't affect a bottom bar. Its menus and popups
open above it.

## The camera notch

On a MacBook display with a notch, and the menu bar hidden, the bar fills
the strip beside the notch, at its height (not the bar's `size`; or the
menu bar's, if taller), and its widgets split around it: those before the
first `Spacer()` go left of the notch, the rest to the right end. The
strip is room windows never get anyway, so the bar costs that display
nothing.

## Clicks

The bar takes clicks without taking focus. Clicking a group shows it;
clicking the layout name switches layout (right click: back). Any widget's
`mouse_callbacks={"Button1": lazy.spawn("...")}` (Button1 left, Button2
middle, Button3 right) runs a command instead.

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
backgrounds and [decorations](decorations.md) are cut to the bar's shape.
A `border` alone is a 1pt outline. Clicks in the margin don't reach the
widgets.

The margin is see-through, as is a transparent bar between pills: with
the menu bar set to hide, it shows there when the pointer brings it
down. Set it to never show (System Settings > Control Center >
"Automatically hide and show the menu bar": Never) if that bothers you;
the bar then goes below it.

## Reference

::: macintile.bar.Bar
