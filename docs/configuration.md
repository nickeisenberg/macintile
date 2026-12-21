# Configuration

`~/.config/macintile/config.py` (or `$XDG_CONFIG_HOME/macintile/`) is
plain Python. It is read at start, and `mod+ctrl+r`
(`lazy.reload_config()`, or Reload in the menu bar) applies all of it
again, as in qtile: keys, float rules, groups and layouts. Windows stay
in the group of the same name; windows of a group you removed join the
group shown on their screen. With an error in the config, the old one is
kept, and a notification says what is wrong; at start, macintile uses the
default config until you fix yours and reload. A config can import its
own helper modules from the same folder; a reload reads them again too.

Start from [the default config](https://github.com/nickeisenberg/macintile/blob/master/src/macintile/default_config.py), which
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
| `screen_indicator` | `ScreenIndicator()` | how the [screen indicator](https://github.com/nickeisenberg/macintile#the-screen-indicator) looks; `None`: none |
| `screens` | none | a list of `Screen(top=bar.Bar(...))` (or `bottom=`), one per display: [the bar](bar.md) |
| `widget_defaults` | none | options every widget takes unless it sets its own: `font`, `fontsize`, `foreground`, `background`, `padding` |
| `click_desktop_on_empty_group` | `False` | switching to an empty group clicks its desktop, so Finder takes focus there and new windows open on that display; needs desktop items shown (Desktop & Dock → Show Items: On Desktop). `False`: macintile takes the keyboard (typing goes nowhere) and the last app stays in front, as on an empty Space |

## Default keys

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

## Keys

`Key(modifiers, key, *commands, desc="")`. Modifiers: `mod1` / `alt` /
`option`, `mod4` / `cmd` / `super`, `control` / `ctrl`, `shift`. Keys:
letters, digits, `Return`, `Tab`, `space`, `Escape`, `BackSpace`,
`F1`-`F12`, the arrows, and punctuation by name (`minus`, `equal`,
`bracketleft`, `semicolon`, `comma`, `period`, `slash`, `grave`, ...).
Key codes follow the US layout.

## Commands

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
| `lazy.open_menu_bar_item("App", item=None)` | open an app's menu bar menu; `item`: which of its icons, by identifier (see [the bar](bar.md)) |
| `lazy.open_apple_menu()` | open the Apple menu (from a click in the bar, under the clicked widget) |
| `lazy.open_settings(page="")` | open System Settings at a page: `"wifi"`, `"bluetooth"`, `"sound"`, `"displays"`, `"focus"`, `"battery"`, `"control_center"`; `""` the app |
| `lazy.toggle_menu_bar()` | hide the bars, to reach the system menu bar there; again to show them |
| `lazy.next_layout()`, `lazy.prev_layout()` | |
| `lazy.focus_screen(1)`, `lazy.next_screen()`, `lazy.prev_screen()` | |
| `lazy.reload_config()`, `lazy.retile()`, `lazy.shutdown()` | |
| `lazy.restart()` | restart macintile in place, code and config, like `macintile service restart`; the same groups stay shown and the same window focused; with a broken config it keeps running and shows a notification |
| `lazy.function(fn, *args)` | `fn(wm, *args)`; `wm` has qtile's `groups_map`, `current_group`, `current_window`, `screens`, ... |

## Groups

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

## Layouts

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

## Float rules

`Match(app=None, bundle_id=None, title=None, func=None)`: strings match
exactly, compiled regexes with `search`, `func(window)` returns a bool.
Every given field must match.
