# Starting at login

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
