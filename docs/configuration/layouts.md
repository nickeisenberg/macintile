# Layouts

A layout places a group's windows. `layouts` in the config lists the ones
to use; each group gets its own copy of every layout, and `mod+Tab`
(`lazy.next_layout()`) switches between them.

```python
from macintile.layout import Columns, Floating, MonadTall

layouts = [
    Columns(margin=4, border_focus="#7e98e8"),
    MonadTall(ratio=0.6),
    Floating(),
]
```

A key runs a layout's command with `lazy.layout.<command>()`, on the
current group's layout. MonadTall also has Columns' `shuffle_left` /
`_right` and `grow_left` / `_right` / `_up` / `_down`, so the same keys
work in both.

## Columns

The screen is split into columns, each showing its windows split
vertically, or stacked (one at a time).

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

## MonadTall

One main window on one side, the rest stacked in a column on the other,
like qtile's (and xmonad's Tall).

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

## Floating

Windows stay where they are. Its border options also give the border of
floating windows in any group that has a `Floating` layout, like qtile's
floating layout.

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

## The border

The focused window's border is drawn over its edge, not around it, so it
never covers a neighbour or the gap between windows. Windows in front of
the focused one cover it, as they would the window. Only the focused
window has one: qtile's `border_normal` and the other border options are
accepted, so a qtile config loads, but not drawn.

## Reference

::: macintile.layout.Columns
    options:
      members:
        - left
        - right
        - up
        - down
        - next
        - previous
        - shuffle_left
        - shuffle_right
        - shuffle_up
        - shuffle_down
        - grow_left
        - grow_right
        - grow_up
        - grow_down
        - toggle_split
        - normalize
        - reset
        - swap_column_left
        - swap_column_right

::: macintile.layout.MonadTall
    options:
      members:
        - left
        - right
        - up
        - down
        - next
        - previous
        - shuffle_up
        - shuffle_down
        - swap_left
        - swap_right
        - swap_main
        - flip
        - grow
        - shrink
        - grow_main
        - shrink_main
        - set_ratio
        - maximize
        - normalize
        - reset

::: macintile.layout.Floating
