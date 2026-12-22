# macintile

A tiling window manager for macOS, inspired by
[qtile](https://qtile.org) and configured in Python. If you know qtile,
the config will look familiar: `Key`, `Group`, `Match`, `lazy`.

```bash
pip install macintile
macintile run
```

- **Layouts**: Columns, MonadTall and Floating, after qtile's.
- **Automatic tiling**: new windows tile by themselves; dialogs,
  fixed-size windows and any your `float_rules` name float.
- **Groups** instead of Spaces, each pinned to a monitor if you like
  (1-6 on the main one, 7-0 on the second).
- **A screen indicator** in each monitor's menu bar:
  `1 (2) 3 4 5 6  columns`; or **a bar** like qtile's, with widgets,
  that can take the place of a hidden menu bar.
- **Global hotkeys**, configured in Python, that the focused app never
  sees.
- **Safe to quit**: every hidden window comes back on screen.
- **Light to install**: only pyobjc, and one Accessibility permission;
  no SIP changes, no Homebrew.

New here? Start with [Install](getting-started/install.md). To change how
it works, see [Configuration](configuration/index.md); for whole configs
to copy, [Examples](examples.md).
