# Overview

`~/.config/macintile/config.py` (or `$XDG_CONFIG_HOME/macintile/`) is
plain Python. If you know qtile, it will look familiar: `Key`, `Group`,
`Match`, `lazy`.

It is read at start, and `mod+ctrl+r` (`lazy.reload_config()`, or Reload
in the menu bar) applies all of it again, as in qtile: keys, float rules,
groups and layouts. Windows stay in the group of the same name; windows of
a group you removed join the group shown on their screen. With an error in
the config, the old one is kept, and a notification says what is wrong; at
start, macintile uses the default config until you fix yours and reload. A
config can import its own helper modules from the same folder; a reload
reads them again too.

Start from
[the default config](https://github.com/nickeisenberg/macintile/blob/master/src/macintile/default_config.py),
which macintile writes for you on first run: it sets up the
[default keys](keys.md#default-keys), groups 1-6 on the main display and
7-0 on the second, the Columns, MonadTall and Floating layouts, a few
float rules, and the screen indicator with its options written out.

## What a config sets

| Name | Default | |
| --- | --- | --- |
| `keys` | none | a list of `Key`: [Keys and commands](keys.md) |
| `groups` | `"1"` … `"9"` | a list of `Group`: [Groups](groups.md) |
| `layouts` | `[Columns()]` | each group gets its own copy of every layout: [Layouts](layouts.md) |
| `float_rules` | none | a list of `Match`; matching windows start floating: [Groups](groups.md#float-rules) |
| `screen_indicator` | `ScreenIndicator()` | how the menu bar's group list looks; `None`: none: [Screens](screens.md#the-screen-indicator) |
| `screens` | none | a list of `Screen(top=bar.Bar(...))`, one per display: [The bar](bar.md) |
| `widget_defaults` | none | options every widget takes unless it sets its own: [Widgets](widgets.md) |
| `click_desktop_on_empty_group` | `False` | switching to an empty group clicks its desktop, so Finder takes focus there and new windows open on that display; needs desktop items shown (Desktop & Dock → Show Items: On Desktop). `False`: macintile takes the keyboard (typing goes nowhere) and the last app stays in front, as on an empty Space |

Options are typed keyword arguments, so an editor or type checker
(pyright, mypy) reading the config completes them and flags a misspelled
option or a wrong type. A misspelled option or a bad colour also fails the
config when it loads.
