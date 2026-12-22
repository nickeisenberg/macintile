"""What a popup menu holds.

Its lines, `Item`, `Submenu`, `Separator` and `Slider`
(`macintile.popup.entries`), and ready-made lines made as the menu opens
(`macintile.popup.lists`): `AppleMenu()`, `Applications()`, `Folder(path)`,
`RecentItems(kind)`, `RecentFiles()`, `Windows()` and `Keys()`.

```python
from macintile.popup import AppleMenu, Item, Separator, Submenu

widget.Menu(" Start", entries=[
    Submenu("Apple", AppleMenu()),
    Separator(),
    Item("Terminal", lazy.spawn("open -a Terminal")),
])
```
"""

from macintile.popup.entries import (
    EMPTY,
    ERROR,
    Entries,
    Entry,
    Item,
    Separator,
    Slider,
    Submenu,
    bind,
    check_entries,
    contents,
    given,
)
from macintile.popup.lists import (
    AppleMenu,
    Applications,
    Folder,
    Keys,
    RecentFiles,
    RecentItems,
    Windows,
)

__all__ = [
    "EMPTY",
    "ERROR",
    "AppleMenu",
    "Applications",
    "Entries",
    "Entry",
    "Folder",
    "Item",
    "Keys",
    "RecentFiles",
    "RecentItems",
    "Separator",
    "Slider",
    "Submenu",
    "Windows",
    "bind",
    "check_entries",
    "contents",
    "given",
]
