"""How widgets' popup menus look: give a widget ``popup=`` one of these.

```python
from macintile.popupstyle import TerminalStyle

hacker = TerminalStyle(foreground="#33ff66", border_style="double")
widget.Volume(popup=hacker)
widget.Battery(popup=hacker.replace(foreground="#ffb000"))
widget.Wlan()  # no popup: the standard macOS menu
```

- ``NativeStyle``: the standard macOS menu (the default).
- ``TerminalStyle``: a character grid with a box-drawn border.
- ``FlatStyle``: a plain list with no border, like dmenu or rofi.
- ``RetroStyle``: classic Mac OS (``theme="mac"``) or Windows 95
  (``theme="win95"``) menus.

A new look is a new subclass: of ``GridStyle`` (draw in cells) or of
``DrawnStyle`` (lay out and draw in points). See their modules.
"""

from macintile.popupstyle.base import (
    Canvas,
    DrawnStyle,
    Layout,
    NativeStyle,
    PopupStyle,
    Row,
    State,
)
from macintile.popupstyle.grid import FlatStyle, Grid, GridStyle, TerminalStyle
from macintile.popupstyle.retro import RetroStyle

__all__ = [
    "Canvas",
    "DrawnStyle",
    "FlatStyle",
    "Grid",
    "GridStyle",
    "Layout",
    "NativeStyle",
    "PopupStyle",
    "RetroStyle",
    "Row",
    "State",
    "TerminalStyle",
]
