# Examples

Complete configs to start from, in
[`config_examples/`](https://github.com/nickeisenberg/macintile/tree/master/config_examples) in the repo. Each is one file: copy it to
`~/.config/macintile/config.py`, or try it first with
`macintile -c path/to/config.py run`.

They all have the same keys, groups and layouts as the config macintile
writes on its first run; only the bar differs. The bars use fonts and
icons every Mac has.

In each file the bar comes first, then the rest, which is the same in
every example. With a config of your own already, copy only the bar's
part, and the imports it needs.

- [**simple**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/simple): a solid dark bar, white separators, the
  standard macOS popups.
- [**pills**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/pills): a see-through bar with the widgets in floating
  rounded pills; terminal-style popups.
- [**powerline**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/powerline): coloured segments joined by arrows; flat
  popups.
- [**menus_and_icons**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/menus_and_icons): a light bar with a Start menu
  of your own, quick-launch buttons and level icons, drawn with app icons,
  Finder's icons and SF Symbols; classic-Mac popups.

For no bar, use
[the config macintile writes on its first run](https://github.com/nickeisenberg/macintile/blob/master/src/macintile/default_config.py):
the macOS menu bar stays, with the groups and the layout added to it.

Every example replaces the macOS menu bar: see
[In place of the menu bar](configuration/bar.md#in-place-of-the-menu-bar).

## Splitting a config into files

One file is the simplest. To switch between several bars, give each a file
of its own in a `themes` folder next to `config.py`:

```
~/.config/macintile/
  config.py        # keys, groups, layouts, rules
  themes/
    __init__.py    # empty: with it, a reload reads the themes again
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
