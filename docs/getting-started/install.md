# Install

```bash
pip install macintile
```

Python 3.10 or newer, on macOS. It brings only pyobjc
(`pyobjc-framework-Cocoa`, `-Quartz` and `-ApplicationServices`): no SIP
changes, no Homebrew.

To work on macintile itself, from a clone:

```bash
pip install -e ".[dev]"
```

To update:

```bash
pip install -U macintile
macintile service restart    # if it runs as a login service
```

There are two ways to run it:

- **In a terminal**, with `macintile run`: it runs while that terminal
  is open and stops with it. Good for trying it out, or for watching its
  log while you change your config. See [First run](first-run.md).
- **As a login service**, with `macintile service enable`: macOS starts
  it in the background every time you log in, and again if it crashes.
  No terminal needs to stay open. This is the way to use it every day.
  See [Starting at login](login.md).

Both need the Accessibility permission, and both read the same config and
write the same log.
