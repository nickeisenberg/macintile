# Example configs

Complete configs to start from. Copy an example's `config.py` to
`~/.config/macintile/config.py` (for `menus_and_icons`, its `apple.png` too),
or try it first with

```sh
macintile -c config_examples/pills/config.py run
```

They all have the same keys, groups and layouts as the config macintile
writes on its first run (see [Default keys](https://nickeisenberg.github.io/macintile/latest/configuration/keys/#default-keys));
only the bar differs. The bars use fonts and icons every Mac has,
but for that apple.

In each file the bar comes first, then the rest, which is the same in every
example. With a config of your own already, copy only the bar's part, and
the imports it needs.

| Example | What you get |
| --- | --- |
| [`macos`](macos/config.py) | A see-through bar like the macOS menu bar's: the Apple menu, the front app's menus, icons and the clock, with the groups added; the standard macOS popups |
| [`floating`](floating/config.py) | One floating bar with rounded ends and a thin outline; terminal-style popups with rounded borders |
| [`pills`](pills/config.py) | A see-through bar with the widgets in floating rounded pills; terminal-style popups |
| [`powerline`](powerline/config.py) | A bar at the bottom, its coloured segments joined by arrows; flat popups |
| [`menus_and_icons`](menus_and_icons/config.py) | A light bar with an Apple menu of your own (apps, folders, recent documents, windows), quick-launch buttons and level icons, drawn with a PNG, app icons, Finder's icons and SF Symbols; classic-Mac popups |

For no bar, use the config macintile writes on its first run
([`default_config.py`](../src/macintile/default_config.py)): the macOS menu
bar stays, with the groups and the layout added to it:
`1 (2) 3 4 5 6  columns`.

Every example but `powerline`, whose bar is at the bottom, replaces the
macOS menu bar: set
System Settings > Control Center > "Automatically hide and show the menu
bar" to **Always**. `mod+ctrl+b` hides the bar to reach the menu bar, and
shows it again.

## Pictures

### `macos`

![macos, the Apple menu open](../docs/images/examples/macos-apple.jpg)

### `floating`

![floating, the Apple menu open](../docs/images/examples/floating-apple.jpg)

### `pills`

![pills, the Apple menu open](../docs/images/examples/pills-apple.jpg)

### `powerline`

![powerline, the Apple menu open](../docs/images/examples/powerline-apple.jpg)

### `menus_and_icons`

![menus_and_icons, the Apple menu open](../docs/images/examples/menus_and_icons-apple.jpg)

The tests load each example (`tests/test_config_examples.py`), so they keep
working as macintile changes.
