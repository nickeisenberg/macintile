# macintile

A tiling window manager for macOS, inspired by
[qtile](https://qtile.org) and configured in Python. If you know qtile,
the config will look familiar: `Key`, `Group`, `Match`, `lazy`.

**Documentation: <https://nickeisenberg.github.io/macintile/>**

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
- **Light to install**: `pip install macintile`, which brings only
  pyobjc, and one Accessibility permission; no SIP changes, no Homebrew.

## Quick start

```bash
pip install macintile
macintile check              # is the Accessibility permission granted?
macintile run                # run in this terminal; ctrl-c quits
macintile service enable     # or: start it at every login
```

Grant the Accessibility permission to your terminal (System Settings →
Privacy & Security → Accessibility) to run it there; the login service
asks for its own. The first run writes the default config to
`~/.config/macintile/config.py`: `alt+Return` opens a terminal,
`alt+1`…`alt+0` switch groups, `ctrl+h/j/k/l` move focus.

## Learn more

- [Getting started](https://nickeisenberg.github.io/macintile/latest/getting-started/install/): install, permissions,
  starting at login, macOS settings
- [Configuration](https://nickeisenberg.github.io/macintile/latest/configuration/): keys, groups, layouts, screens, the
  bar and its widgets, menus, decorations
- [Example configs](config_examples/): complete configs to copy

## Limitations

- Windows on other Spaces, and in native macOS fullscreen, are left
  alone.
- Hidden windows leave a 1px sliver in a corner of the screen.
- The border can trail a window being dragged by a frame.
- A window's own corner radius comes from a private SkyLight call; if a
  future macOS drops it, borders fall back to a radius of 10.
- Key codes assume a US keyboard layout.
- `AppMenu` shows as many menus as fit: an app with more menus than the
  room left pushes the widgets after it off the bar. It shows what an
  app publishes to Accessibility, which for a few apps may be less than
  their menu bar shows.
- The private SkyLight calls could change in a future macOS; focusing
  then falls back to the public API, which works less well across
  monitors.
- Apps can refuse to get smaller than a minimum size (Chrome stops at
  500x375). macintile learns it and gives such windows the room they need,
  but when the windows in a column can't all fit at their minimum (three
  Chrome windows on a 1080px display), they overlap evenly.

## Development

### How it works

- **Windows** are moved and sized through the Accessibility API, the
  same way Rectangle and Amethyst do it.
- **Groups.** macOS has no public API for Spaces, so a hidden group's
  windows are moved into a corner of their screen, with a 1px sliver
  left on it (as AeroSpace does), the corner chosen so they don't land on
  the other monitor.
- **Focus.** Focusing a window goes through private SkyLight calls, as
  yabai and AeroSpace do, because macOS often ignores Accessibility
  focus requests from a background process; it falls back to the public
  API. An empty group takes the keyboard off other groups' windows:
  macintile makes itself the front app. With
  `click_desktop_on_empty_group = True` it instead clicks the empty
  desktop at the screen's centre and puts the cursor back, so Finder
  takes focus and the active menu bar moves to that display. The windows
  of the group just hidden still show there for a moment, so it looks
  again every 50ms (up to 300ms) before clicking. With desktop items
  hidden, a desktop click doesn't activate Finder.
- **Apps** are followed through NSWorkspace and per-app AX observers. An
  app that never announces its launch (a bare executable such as a
  non-bundled `alacritty`) is picked up when it comes to the front, or
  by a rescan every 2 seconds.

### Code structure

| Module | Role |
| --- | --- |
| `config`, `lazy`, `keys`, `confreader`, `default_config` | the config API (`Key`, `Group`, `Match`, `lazy`), key parsing, loading the config file, the default config |
| `layout/` | `Layout` base (`base.py`), `Columns`, `MonadTall` (`xmonad.py`, as in qtile), `Floating`: pure, no OS |
| `group`, `screen`, `window` | groups, screens and managed windows at run time |
| `rules`, `status`, `geometry` | which windows tile or float, the screen indicator's text, rectangles and parking spots |
| `bar/config.py`, `bar/layout.py`, `widget/` | the bar's config (`Bar`), where it and its widgets go (notch included), the widgets (one module each, as in qtile): pure, no OS |
| `popup/`, `popupstyle/` | what a popup menu holds (`entries.py`) and the ready-made lines made as it opens (`lists.py`, which reaches `native/` only when its lines are made); how it looks: the styles, and the behaviour all drawn ones share (`Controller`): pure, no OS |
| `decoration`, `canvas`, `options` | the bar's decorations; the drawing API popups and decorations share (and `Recording`, which keeps drawing as data); the option checks of styles and decorations: pure, no OS |
| `core/manager.py`, `bar/manager.py` | `WindowManager` (as qtile's `core/manager.py`): joins the native layer to the pure modules, runs commands; `BarManager`: the bars at run time (windows, timers, clicks) |
| `core/state.py` | which group each window was in, kept across a restart (as qtile's `core/state.py`) |
| `native/` | everything that calls macOS: AX wrappers (`ax.py`), private APIs (`skylight.py`), displays, app tracking (`apps.py`), notifications (`events.py`), hotkeys and input (`input.py`), the run loop, the screen indicator (`statusbar.py`), the bar's window (`bar.py`), other apps' menu bar items (`menubaritem.py`), what the bar's Wlan, Battery, Volume and VPN read and set (`wifi.py`, `battery.py`, `volume.py`, `vpn.py`), recent apps, documents and files (`recent.py`), widgets' popup menus (`popup.py` the macOS menu, `popuppanel.py` the drawn ones), the `Canvas` drawn with AppKit (`canvas.py`), the focus border (`border.py`), start at login (`autostart.py`, `launcher.swift`) |
| `cli/` | the `macintile` command: `main.py`, `parser.py`, one module per command in `commands/` |
| `errors`, `instance`, `permission`, `paths`, `log_utils` | the error users see, one-copy-at-a-time lock, the Accessibility check, file locations, logging |
| `typings/` (repo root) | type stubs for the pyobjc names `native/` uses |

Only `core/manager.py` and `bar/manager.py` join the two: the pure modules
never import `native/`, so they can be tested without a window server.

### Tests and type checking

```bash
pip install -e ".[dev]"
pytest              # layouts, groups, config, rules; on macOS also pyobjc
ruff check && ruff format --check
pyright             # the whole project, native/ included
```

`native/` calls macOS through pyobjc, which builds its modules when the
program runs, so type checkers can't see them. `typings/` holds type
stubs for exactly the Apple names macintile uses, so pyright checks
`native/` like the rest. `tests/test_native_names.py` keeps them honest:
every Apple name `native/` uses must exist in pyobjc and be declared in
`typings/`, and every stub must exist in pyobjc. CI runs it on macOS 15 and
26, so an API missing on one of them fails there, not on your Mac.
Using a new Apple name in `native/` means adding it to `typings/`.

### Versions and releases

The version is written in one place, `pyproject.toml`. Between releases
it is the next one with `.dev0` (`0.1.0.dev0`). Run from a git checkout,
`macintile --version` (and the first log line) shows more: the commits
since the last release tag and the commit, `0.1.0.dev7+g2a75fe3`. An
install from a git URL or with `pip install .` shows the same, as of
when it was built: the build records it in the wheel. An editable
install always shows the checkout as it is now.

To release:

1. Set the version in `pyproject.toml` (`0.1.0`), and rename the
   CHANGELOG's "macintile master branch:" heading to
   "macintile 0.1.0, released <date>:" with a new empty one above it.
2. Commit, tag the commit (`git tag -a v0.1.0 -m ...`) and push both
   (`git push --follow-tags`). The tag starts the Release workflow: it
   checks that the tag matches `pyproject.toml`, builds, waits for CI on
   that commit, and only if CI passed publishes to PyPI and makes a GitHub
   release. If a CI job failed or found no runner, re-run CI, then re-run
   the Release workflow. The tag also adds the docs' snapshot of that
   version, and points `latest` at it.
3. Set the next development version (`0.2.0.dev0`) and commit.

CI (`.github/workflows/ci.yml`) runs ruff, the tests on Python 3.10, 3.12
and 3.13, compiles the launcher and checks the build, on macOS, for every
commit to master and every pull request.

## License

MIT; see [LICENSE](LICENSE).
