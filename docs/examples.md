# Examples

Complete configs to start from, in
[`config_examples/`](https://github.com/nickeisenberg/macintile/tree/master/config_examples) in the repo. Each is one file: copy it to
`~/.config/macintile/config.py`, or try it first with
`macintile -c path/to/config.py run`.

They all have the same keys, groups and layouts as the config macintile
writes on its first run; only the bar differs. The bars use fonts and
icons every Mac has.

- [**no_macintile_bar**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/no_macintile_bar): no bar of macintile's; the
  macOS menu bar stays, with the groups and the layout added to it. The
  config macintile writes on its first run.
- [**simple**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/simple): a solid dark bar, white separators, the
  standard macOS popups.
- [**pills**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/pills): a see-through bar with the widgets in floating
  rounded pills; terminal-style popups.
- [**powerline**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/powerline): coloured segments joined by arrows; flat
  popups.
- [**menus_and_icons**](https://github.com/nickeisenberg/macintile/tree/master/config_examples/menus_and_icons): a light bar with a Start menu
  of your own, quick-launch buttons and level icons, drawn with app icons,
  Finder's icons and SF Symbols; classic-Mac popups.

Every example but no_macintile_bar replaces the macOS menu bar: see
[In place of the menu bar](configuration/bar.md#in-place-of-the-menu-bar).
