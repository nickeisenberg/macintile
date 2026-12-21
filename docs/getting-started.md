# Getting started

## Install

```bash
pip install macintile                     # from PyPI
pip install -e ".[dev]"                   # from a clone, to work on it
```

Python 3.10 or newer. Dependencies: `pyobjc-framework-Cocoa`, `-Quartz`
and `-ApplicationServices`.

## Running

There are two ways to run macintile:

- **In a terminal**, with `macintile run`: it runs while that terminal
  is open and stops with it. Good for trying it out, or for watching its
  log while you change your config.
- **As a login service**, with `macintile service enable`: macOS starts
  it in the background every time you log in, and again if it crashes.
  No terminal needs to stay open. This is the way to use it every day.

Both need the Accessibility permission (below), and both read the same
config and write the same log.

### Permission

macintile moves other apps' windows and listens to the keyboard through
the Accessibility API, so the app that starts it needs the
Accessibility permission: System Settings → Privacy & Security →
Accessibility. Which app that is depends on how you run it:

- **In a terminal**: the **terminal** app (Alacritty, Ghostty, iTerm,
  ...). Under tmux it is still the terminal that runs tmux; after
  granting, quit the terminal and `tmux kill-server`, as old sessions
  keep the old permission. A terminal opened through an AppleScript
  wrapper app shows up in the list as **applet**: that is the wrapper,
  and the one to turn on.
- **As a login service**: **Macintile**. macOS asks the first time the
  service starts.

`macintile check` tells you whether the permission is granted: to the
terminal you run it in, or, if macintile is already running, that it has
it.

### In a terminal

```bash
macintile run              # run in this terminal; ctrl-c quits
macintile run --verbose    # with debug messages
macintile check            # permission, config, log file, login service
macintile --version
```

It quits on ctrl-c, `alt+shift+q` or Quit in the menu bar, and puts
every hidden window back on screen. It also writes down which group each
window was in (`~/.local/state/macintile/groups.json`), so when it starts
again, windows whose apps kept running go back to their groups.

### As a login service

```bash
macintile service enable    # start now, and at every login
macintile service status    # enabled? running? which version, and is it out of date?
macintile service restart   # restart it, e.g. after an update
macintile service disable   # stop it, and no longer start it at login
```

`service enable` builds a small app, `~/Applications/Macintile.app`, and
a LaunchAgent, `~/Library/LaunchAgents/local.macintile.plist`, that tells
macOS to start it at login, and again after a crash (not after you quit
it). Grant Accessibility to **Macintile** when macOS asks; it starts
within 10 seconds.

- The app is a small compiled launcher (needs `swiftc`, from the Xcode
  Command Line Tools) that runs `python -m macintile run` from the Python
  `service enable` was run with, as its child. So the permission belongs
  to Macintile, not to Python or your terminal.
- What it runs is written to `~/.local/state/macintile/command`, not into
  the app: enabling again (another venv, `--config` another file) leaves
  the app unchanged, and macOS keeps its permission. The app is only
  rebuilt when its launcher changes, and then asks for the permission
  again.
- Only one macintile runs at a time. If you `macintile run` in a terminal
  while the service runs, the new one says so and exits.
- To update: `pip install -U macintile && macintile service restart`.
- `service restart` keeps your windows in their groups, as any quit
  does. After a crash, macOS starts macintile again, and windows the
  crashed one had hidden come back on screen, but in the groups shown on
  their displays: a crash leaves no time to write the groups down.

### Config and log files

The first time macintile runs without a config file, it writes
[the default one](https://github.com/nickeisenberg/macintile/blob/master/src/macintile/default_config.py) to
`~/.config/macintile/config.py` (or under `$XDG_CONFIG_HOME`) for you to
edit; delete it to get the default back. `--config PATH` (before the
command: `macintile --config PATH run`) uses another file, which must
exist.

It logs to `~/.local/state/macintile/macintile.log` (under
`$XDG_STATE_HOME`), rotated at 1 MB with 3 old files kept, and, run in a
terminal, to the terminal too; `--log-file PATH` puts it elsewhere.

## macOS settings

Two settings help:

- **Use one Space per display.** macintile only sees windows on the
  current Space.
- **Turn off "Displays have separate Spaces"** (Desktop & Dock, needs a
  log out) with two monitors: hidden windows are parked at a screen's
  corner, which is more reliable when displays share one Space.

With `click_desktop_on_empty_group = True`, also keep **desktop items
shown** (Desktop & Dock → Show Items: On Desktop). With them hidden,
clicking the desktop doesn't activate Finder, yours or macintile's
click alike, and an empty group keeps the last app in front.
