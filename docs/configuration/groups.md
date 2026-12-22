# Groups

A group is a workspace: it holds its own windows, and a key shows it.
macintile uses groups instead of macOS Spaces.

```python
from macintile.config import Group, Match

groups = [
    Group("1", screen_affinity=0),
    Group("9", screen_affinity=1, matches=[Match(app="Slack")]),
    Group(
        "0",
        label="10",
        screen_affinity=1,
        matches=[Match(app="Spotify"), Match(app="Mail")],
    ),
]
```

## Pinning a group to a display

`screen_affinity` pins the group to a display: 0 is the main one (with the
menu bar), then the others left to right. A pinned group always shows on
its display; with that display unplugged it uses the current one.

## Sending apps to a group

`matches` sends an app's windows to the group, like qtile's: a new window
matching any of its `Match`es opens there, whichever group you are on; with
several groups matching, the first one wins. If the group isn't shown, the
window is hidden with it, and shows when you go there (an app that takes
focus as it opens takes you there). macintile starting puts matched windows
back in their group, too.

To find an app's name: it is the name in the Applications folder without
`.app` ("Microsoft Outlook"), not always the one in the menu bar
("Outlook"). `macintile run --verbose` logs every window it picks up, as
`managing <Window Microsoft Outlook: 'Inbox'> in group 1`. A bundle ID
never changes with the app's name or your language: `osascript -e 'id of
app "Microsoft Outlook"'` prints it, for `Match(bundle_id=...)`.

## Float rules

`float_rules` is a list of `Match`es too: windows that match start
floating, in any group. Dialogs and fixed-size windows float anyway.

```python
import re

float_rules = [
    Match(app="System Settings"),
    Match(title=re.compile(r"^Preferences")),
]
```

## Reference

::: macintile.config.Group

::: macintile.config.Match
