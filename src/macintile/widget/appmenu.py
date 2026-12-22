"""AppMenu.

The front app's menus (its name, File, Edit, ...), as in the macOS menu bar.
"""

from __future__ import annotations

import os
import time
from typing import Any

from macintile.widget.base import Context, Piece, Widget

# What reads the front app's menu bar: `macintile.native.menubaritem`,
# which the bar (`bars`) hands in, so widgets stay free of macOS
# frameworks.
_backend: Any = None

REFRESH = 5.0  # seconds: an app's titles are read again this often
# The titles are read on macintile's main thread. An app that answers
# slowly (hung: each read waits out Accessibility's timeout) is left
# alone this long, so it can't stall macintile again and again.
SLOW = 0.1  # seconds: a read this long counts as slow
BACKOFF = 30.0  # seconds

_clock = time.monotonic  # tests replace it


def use_backend(backend: Any) -> None:
    """Set where the widget reads its state from.

    The bar sets the macOS one; the widget module itself imports no AppKit, so
    tests can pass a fake.
    """
    global _backend
    _backend = backend


class AppMenu(Widget):
    """The menus of the app in front, as the macOS menu bar shows them.

    The app's name (bold), then File, Edit, View, ... The Apple menu is left
    out (that is `AppleLogo`). Clicking a title opens its menu under it, in
    the widget's `popup` style; picking an item does what it does in the app.

    Any app works: every app publishes its menu bar the same way. On an empty
    group macintile itself is in front, and it shows nothing (the last app's
    menus would act on windows hidden in another group); with
    `click_desktop_on_empty_group` in the config, it shows Finder's.

    Args:
        show_app_name: Show the app's own menu, its name. False leaves it out.
        spacing: Room around each title, in points.
        **kwargs: The options every widget takes: see `Widget`.
    """

    anchor_piece = True
    update_interval = 0.5  # the front app's menus change without telling us

    def __init__(
        self,
        *,
        show_app_name: bool = True,
        spacing: float = 7,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not isinstance(spacing, (int, float)) or spacing < 0:
            raise ValueError(f"AppMenu: bad spacing {spacing!r}")
        self.show_app_name = bool(show_app_name)
        self.spacing = float(spacing)
        self._pid: int | None = None
        self._titles: list[str] = []
        self._read = 0.0  # when the titles were read (_clock)
        self._slow: dict[int, float] = {}  # pid: when it may be read again

    def poll(self) -> None:
        self._refresh(again_after=REFRESH)

    def pieces(self, ctx: Context) -> list[Piece]:
        self._refresh()  # the front app may have changed since the poll
        out = []
        for i, title in enumerate(self._titles):
            if i == 0 or not title or (i == 1 and not self.show_app_name):
                continue  # the Apple menu; an untitled item
            key = (self._pid, i, title)
            out.append(Piece(title, key=key, pad=self.spacing, bold=i == 1))
        return out

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button != 1 or key is None:
            return
        pid, index, title = key
        ctx.wm.open_app_menu(pid, index, title)

    def _refresh(self, again_after: float | None = None) -> None:
        """Read the front app's titles if the front app changed.

        Args:
            again_after: Also read them if they were read this many seconds
                ago.
        """
        if _backend is None:
            return
        pid = _backend.front_pid()
        if pid is None:
            return  # none for a moment: keep what is shown
        if pid == os.getpid():
            # macintile in front: an empty group. Its last app's menus
            # would act on that app, its windows hidden in another group
            self._pid, self._titles = None, []
            return
        now = _clock()
        if now < self._slow.get(pid, 0.0):
            if pid != self._pid:  # its menus wouldn't answer either
                self._pid, self._titles = pid, []
            return
        stale = again_after is not None and now - self._read >= again_after
        if pid != self._pid or stale:
            self._pid = pid
            self._titles = _backend.menu_titles(pid)
            self._read = _clock()
            if self._read - now >= SLOW:
                self._slow[pid] = self._read + BACKOFF
            else:
                self._slow.pop(pid, None)
