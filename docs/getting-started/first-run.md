# Permissions and first run

## The Accessibility permission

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

## Running in a terminal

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

## The config file

The first time macintile runs without a config file, it writes
[the default one](https://github.com/nickeisenberg/macintile/blob/master/src/macintile/default_config.py)
to `~/.config/macintile/config.py` (or under `$XDG_CONFIG_HOME`) for you
to edit; delete it to get the default back. `--config PATH` (before the
command: `macintile --config PATH run`) uses another file, which must
exist. [Configuration](../configuration/index.md) explains what goes in it.

## The log

It logs to `~/.local/state/macintile/macintile.log` (under
`$XDG_STATE_HOME`), rotated at 1 MB with 3 old files kept, and, run in a
terminal, to the terminal too; `--log-file PATH` puts it elsewhere.
