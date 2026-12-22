# Examples

Complete configs to start from, in
[`config_examples/`](https://github.com/nickeisenberg/macintile/tree/master/config_examples) in the repo. Copy an
example's `config.py` to `~/.config/macintile/config.py` (for
`menus_and_icons`, its `apple.png` too), or try it first with
`macintile -c path/to/config.py run`.

They all have the same keys, groups and layouts as the config macintile
writes on its first run; only the bar differs. The bars use fonts and
icons every Mac has, but for that apple.

In each file the bar comes first, then the rest, which is the same in
every example. With a config of your own already, copy only the bar's
part, and the imports it needs.

## The examples

Every example but powerline, whose bar is at the bottom, replaces the
macOS menu bar: see
[In place of the menu bar](configuration/bar.md#in-place-of-the-menu-bar).

### macos

A see-through bar like the macOS menu bar's: the Apple menu, the front
app's menus, icons and the clock, with the groups added; the standard
macOS popups.
[Its config](https://github.com/nickeisenberg/macintile/tree/master/config_examples/macos).

[![macos, the Apple menu open](images/examples/macos-apple.jpg)](images/examples/macos-apple.jpg)

[![macos, the volume menu open](images/examples/macos-widget.jpg)](images/examples/macos-widget.jpg)

### floating

One floating bar with rounded ends and a thin outline; terminal-style
popups with rounded borders.
[Its config](https://github.com/nickeisenberg/macintile/tree/master/config_examples/floating).

[![floating, the Apple menu open](images/examples/floating-apple.jpg)](images/examples/floating-apple.jpg)

[![floating, the battery menu open](images/examples/floating-widget.jpg)](images/examples/floating-widget.jpg)

### pills

A see-through bar with the widgets in floating rounded pills;
terminal-style popups.
[Its config](https://github.com/nickeisenberg/macintile/tree/master/config_examples/pills).

[![pills, the Apple menu open](images/examples/pills-apple.jpg)](images/examples/pills-apple.jpg)

[![pills, the volume menu open](images/examples/pills-widget.jpg)](images/examples/pills-widget.jpg)

### powerline

A bar at the bottom of the screen, its coloured segments joined by
arrows; flat popups.
[Its config](https://github.com/nickeisenberg/macintile/tree/master/config_examples/powerline).

[![powerline, the Apple menu open](images/examples/powerline-apple.jpg)](images/examples/powerline-apple.jpg)

[![powerline, the Control Center menu open](images/examples/powerline-widget.jpg)](images/examples/powerline-widget.jpg)

### menus_and_icons

A light bar with an Apple menu of your own, quick-launch buttons and
level icons, drawn with a PNG, app icons, Finder's icons and SF Symbols;
classic-Mac popups.
[Its config](https://github.com/nickeisenberg/macintile/tree/master/config_examples/menus_and_icons).

[![menus_and_icons, the Apple menu open](images/examples/menus_and_icons-apple.jpg)](images/examples/menus_and_icons-apple.jpg)

[![menus_and_icons, the volume menu open](images/examples/menus_and_icons-widget.jpg)](images/examples/menus_and_icons-widget.jpg)

## Without a bar

For no bar, use
[the config macintile writes on its first run](https://github.com/nickeisenberg/macintile/blob/master/src/macintile/default_config.py):
the macOS menu bar stays, with the groups and the layout added to it.

## Splitting a config into files

One file is the simplest. To switch between several bars, give each a file
of its own in a `themes` folder next to `config.py`:

```
~/.config/macintile/
  config.py        # keys, groups, layouts, rules
  themes/
    pills.py       # the bar's part of an example, and its imports
    powerline.py
```

(`menus_and_icons`' bar also needs the "apps" part above it.) Then
pick one in `config.py`:

```python
from themes import pills as theme

screens = theme.screens
widget_defaults = theme.widget_defaults
screen_indicator = theme.screen_indicator
```

To change the bar, change the name in the import and reload the config
(`mod+ctrl+r`): a reload reads the theme files again too.
