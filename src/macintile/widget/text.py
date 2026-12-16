"""Widgets that show text: the layout, the window, the time, your own."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from macintile.popup import Entry, Item, Separator
from macintile.widget.base import (
    Context,
    Piece,
    Widget,
    check_format,
    to_pieces,
)

log = logging.getLogger(__name__)


class CurrentLayout(Widget):
    """The name of the layout of the group on this bar's screen.
    ``fmt``: ``"{}"`` is the name. A click (left / right) switches to
    the next / previous layout."""

    def __init__(self, *, fmt: str = "{}", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.fmt = check_format("CurrentLayout", "fmt", fmt, name="columns")

    def pieces(self, ctx: Context) -> list[Piece]:
        group = ctx.screen.group
        if group is None:
            return []
        name = group.layout.name
        return [Piece(self.fmt.format(name, name=name))]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        group = ctx.screen.group
        if group is None:
            return
        if button == 1:
            group.next_layout()
        elif button == 3:
            group.prev_layout()


class WindowName(Widget):
    """The title of the focused window of the group on this bar's screen.
    It takes the bar's free room, and is cut short with "…" to fit.

    ``fmt``: ``"{}"`` / ``{name}`` is the title, ``{app}`` the app's
    name; ``empty_text``: shown when the group has no window;
    ``for_current_screen``: show the focused screen's window on every
    bar."""

    stretch = True
    update_interval = 1.0  # titles change without telling us

    def __init__(
        self,
        *,
        fmt: str = "{}",
        empty_text: str = "",
        for_current_screen: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.fmt = check_format(
            "WindowName", "fmt", fmt, name="title", app="App"
        )
        self.empty_text = empty_text
        self.for_current_screen = for_current_screen

    def pieces(self, ctx: Context) -> list[Piece]:
        screen = ctx.focused_screen if self.for_current_screen else ctx.screen
        group = screen.group if screen is not None else None
        win = group.current_window if group is not None else None
        if win is None:
            return [Piece(self.empty_text)] if self.empty_text else []
        name = win.name
        return [Piece(self.fmt.format(name, name=name, app=win.app))]


class Clock(Widget):
    """The time, as ``strftime`` writes ``format``: ``"%H:%M"`` by
    default, ``"%a %d %b %H:%M"`` for the date too."""

    def __init__(
        self,
        *,
        format: str = "%H:%M",
        update_interval: float = 1.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not isinstance(format, str):
            raise ValueError(f"Clock: format must be a string: {format!r}")
        self.format = format
        self.update_interval = update_interval

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(time.strftime(self.format))]


class TextBox(Widget):
    """Fixed text. Give it a ``mouse_callbacks`` to make it a button."""

    def __init__(self, text: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.text = str(text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.text)] if self.text else []


class AppleLogo(Widget):
    """The Apple logo; a click opens the Apple menu (About This Mac,
    System Settings, Sleep, ...) under it, as the logo in the menu bar
    does. ``text``: what it shows (U+F8FF, the logo in Apple's fonts)."""

    def __init__(self, text: str = "\uf8ff", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.text = str(text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.text)]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_apple_menu()


class ControlCenter(Widget):
    """A system menu; a click opens a menu under it of System Settings
    pages: Wi-Fi, Bluetooth, Sound, Displays, Focus, Battery, Control
    Center. ``text``: what it shows."""

    def __init__(self, text: str = "\u2630", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.text = str(text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece(self.text)]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.show_popup(self.menu(ctx.wm), self.popup)

    def menu(self, wm: Any) -> list[Entry]:
        def page(title: str, name: str) -> Item:
            return Item(title, lambda: wm.open_settings(name))

        return [
            page("Wi-Fi…", "wifi"),
            page("Bluetooth…", "bluetooth"),
            page("Sound…", "sound"),
            page("Displays…", "displays"),
            page("Focus…", "focus"),
            page("Battery…", "battery"),
            page("Control Center…", "control_center"),
            Separator(),
            page("System Settings…", ""),
        ]


class Sep(Widget):
    """A vertical line between widgets: ``linewidth`` points wide,
    ``size_percent`` of the bar's height, in ``foreground``, with
    ``padding`` points of room either side."""

    def __init__(
        self,
        *,
        linewidth: float = 1,
        size_percent: float = 80,
        padding: float = 2,
        **kwargs: Any,
    ) -> None:
        super().__init__(padding=padding, **kwargs)
        if not isinstance(linewidth, (int, float)) or linewidth < 0:
            raise ValueError(f"Sep: bad linewidth {linewidth!r}")
        if not isinstance(size_percent, (int, float)) or not (
            0 <= size_percent <= 100
        ):
            raise ValueError(f"Sep: bad size_percent {size_percent!r}")
        self.linewidth = float(linewidth)
        self.size_percent = float(size_percent)

    def pieces(self, ctx: Context) -> list[Piece]:
        return [Piece("", pad=self.linewidth / 2)]


class Spacer(Widget):
    """Empty room. ``length`` None: all the free room (shared with the
    other stretching widgets); a number: that many points.

    On a display with a camera notch (the menu bar hidden), the first
    stretching Spacer is where the notch goes: the widgets before it go
    left of the notch, the rest right of it."""

    def __init__(self, length: float | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        if length is not None and (
            not isinstance(length, (int, float)) or length < 0
        ):
            raise ValueError(f"Spacer: bad length {length!r}")
        self.length = length
        self.stretch = length is None


class GenPollText(Widget):
    """What ``func()`` returns, called every ``update_interval`` seconds:
    a string, a ``Text`` (for colours: ``Text("online", color="#7ec27e")``),
    a list of them, or None to show nothing.

    ``func`` runs in a thread of its own, so a slow one (a command, a
    network call) does not hold macintile up; while it runs, the bar keeps
    showing the last result. An error shows "!" (and is logged)."""

    def __init__(
        self,
        func: Callable[[], Any],
        *,
        update_interval: float = 5.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not callable(func):
            raise ValueError(f"GenPollText: func is not callable: {func!r}")
        self.func = func
        self.update_interval = update_interval
        self.value: Any = None
        self._running = False

    def poll(self) -> None:
        if self._running:  # the last call isn't back yet
            return
        self._running = True
        threading.Thread(
            target=self._run, name=type(self).__name__, daemon=True
        ).start()

    def _run(self) -> None:
        try:
            value = self.func()
            to_pieces(value)  # a wrong type is the function's error
        except Exception:
            log.exception("%s: %r failed", type(self).__name__, self.func)
            value = "!"
        self.value = value
        self._running = False
        self.changed = True

    def pieces(self, ctx: Context) -> list[Piece]:
        return to_pieces(self.value)
