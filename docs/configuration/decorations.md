# Decorations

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

Each takes `group=True`: neighbouring widgets that have the same
decoration object share one (one pill around all of them). Only widgets
that show something are decorated, so a Spacer or an empty WindowName
isn't. `Pill` and `Powerline` are drawn under the widget's own
`background`, `Underline` and `Border` over it. Like popup styles,
decorations are frozen (`.replace(...)`).

## Your own decoration

A new decoration subclasses `macintile.decoration.Decoration` and fills in
`draw(canvas, ctx)` (and `room(height)`, the points it needs beside the
widget, as a powerline arrow does), drawing on the same `Canvas` as the
popup styles.

## Reference

::: macintile.decoration.Pill

::: macintile.decoration.Powerline

::: macintile.decoration.Underline

::: macintile.decoration.Border
