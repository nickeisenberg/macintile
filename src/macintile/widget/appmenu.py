"""AppName and AppMenu.

The front app's name (its own menu) and its menus (File, Edit, ...), the two
parts of the macOS menu bar after the Apple menu. Both read the front app's
menu bar through one reader, `_front`, so two widgets don't read it twice.
"""

from __future__ import annotations

import os
import time
from collections.abc import Mapping
from typing import Any

from macintile.widget.base import (
    AppIcon,
    Context,
    Picture,
    Piece,
    Widget,
    default_size,
)

# What reads the front app's menu bar: `macintile.native.menubaritem`,
# which the bar (`bars`) hands in, so widgets stay free of macOS
# frameworks.
_backend: Any = None

REFRESH = 5.0  # seconds: an app's titles are read again this often
# The titles are read on macintile's main thread. An app that answers
# slowly (hung: each read waits out Accessibility's timeout) is left
# alone for a while, so it can't stall macintile again and again: RETRY,
# then twice as long each time it is slow again, up to BACKOFF. An app
# that is only starting is slow once or twice, then answers.
SLOW = 0.1  # seconds: a read this long counts as slow
RETRY = 1.0  # seconds; an app that gave no titles is read again as soon
BACKOFF = 30.0  # seconds

_clock = time.monotonic  # tests replace it


def use_backend(backend: Any) -> None:
    """Set where the widgets read their state from.

    The bar sets the macOS one; the widget module itself imports no AppKit, so
    tests can pass a fake.
    """
    global _backend
    _backend = backend


class _FrontApp:
    """The front app's menu bar titles, read when it changes or goes stale.

    Attributes:
        pid: The front app. None: none to show (macintile itself in front).
        titles: Its menu bar's titles: the Apple menu, its name, File, ...
            [] if it hasn't answered yet.
    """

    def __init__(self) -> None:
        self._reset(None)

    def _reset(self, backend: Any) -> None:
        self._backend = backend  # the one these were read from
        self.pid: int | None = None
        self.titles: list[str] = []
        self._read = 0.0  # when the titles were read (_clock)
        # A slow app's pid: when it may be read again, and that wait
        self._slow: dict[int, tuple[float, float]] = {}
        self._known: dict[int, list[str]] = {}  # pid: the last it gave
        self._paths: dict[int, str | None] = {}  # pid: its app

    def refresh(self, again_after: float | None = None) -> None:
        """Read the front app's titles if the front app changed.

        Args:
            again_after: Also read them if they were read this many seconds
                ago.
        """
        if _backend is None:
            return
        if _backend is not self._backend:  # a new backend: start afresh
            self._reset(_backend)
        pid = _backend.front_pid()
        if pid is None:
            return  # none for a moment: keep what is shown
        if pid == os.getpid():
            # macintile in front: an empty group. Its last app's menus
            # would act on that app, its windows hidden in another group
            self.pid, self.titles = None, []
            return
        now = _clock()
        again, wait = self._slow.get(pid, (0.0, 0.0))
        if now < again:
            if pid != self.pid:  # back to it: what it showed before
                self.pid, self.titles = pid, self._known.get(pid, [])
            return
        if again_after is not None and not self.titles:
            again_after = min(again_after, RETRY)  # it may be starting
        stale = again_after is not None and now - self._read >= again_after
        if pid != self.pid or stale:
            self.pid = pid
            self.titles = _backend.menu_titles(pid)
            self._read = _clock()
            if self._read - now >= SLOW:
                wait = min(2 * wait or RETRY, BACKOFF)
                self._slow[pid] = (self._read + wait, wait)
                # no answer in time: its menus are most likely as before
                self.titles = self.titles or self._known.get(pid, [])
            else:
                self._slow.pop(pid, None)
            self._known[pid] = self.titles

    def path(self) -> str | None:
        """The front app's .app (or executable), if it is known."""
        if self.pid is None or _backend is None:
            return None
        if self.pid not in self._paths:
            self._paths[self.pid] = _backend.app_path(self.pid)
        return self._paths[self.pid]


_front = _FrontApp()


def _open_menu(ctx: Context, key: Any, button: int) -> None:
    """A click on a title: open that menu of the app's menu bar."""
    if button != 1 or key is None:
        return
    pid, index, title = key
    ctx.wm.open_app_menu(pid, index, title)


class AppName(Widget):
    """The name of the app in front, as the macOS menu bar shows it.

    A click opens the app's own menu (About, Settings, Hide, Quit, ...) under
    it, in the widget's `popup` style. `AppMenu` shows the app's other menus:
    put the two side by side for the macOS menu bar, or apart (Mac OS 9 kept
    the app's name at the right).

    On an empty group macintile itself is in front, and it shows nothing (the
    last app's menu would act on windows hidden in another group); with
    `click_desktop_on_empty_group` in the config, it shows Finder's.

    Example:
        `AppName(bold=False, icon={"Finder": Picture("finder.png")})`

    Args:
        bold: In the bold version of the widget's font, as macOS shows it.
        icon: An icon before the name. None or False: none. True: the app's
            own. A table, `{"Finder": Picture(...), ...}`: by the app's name
            (its .app's, without `.app`), a picture in place of its own; an
            app not in it shows its own.
        **kwargs: The options every widget takes: see `Widget`.
    """

    anchor_piece = True
    update_interval = 0.5  # the front app changes without telling us

    def __init__(
        self,
        *,
        bold: bool = True,
        icon: bool | Mapping[str, Picture] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if icon is not None and not isinstance(icon, (bool, Mapping)):
            raise ValueError(
                f"AppName: icon must be True, False or a table: {icon!r}"
            )
        if isinstance(icon, Mapping):
            for name, picture in icon.items():
                if not isinstance(name, str) or not isinstance(
                    picture, Picture
                ):
                    raise ValueError(
                        "AppName: icon's table maps an app's name to a "
                        f"Picture: {name!r}: {picture!r}"
                    )
        self.bold = bool(bold)
        self.icon = icon
        self._own: dict[str, Picture] = {}  # an app's path: its own icon

    def poll(self) -> None:
        _front.refresh(again_after=REFRESH)

    def pieces(self, ctx: Context) -> list[Piece]:
        _front.refresh()  # the front app may have changed since the poll
        titles = _front.titles
        title = titles[1] if len(titles) > 1 else ""
        if not title:
            return []
        key = (_front.pid, 1, title)
        picture = self._picture()
        if picture is None:
            return [Piece(title, key=key, bold=self.bold)]
        image = picture.icon(default_size(self))
        return [
            Piece(title, key=key, image=image),
            Piece(" " + title, key=key, bold=self.bold),
        ]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        _open_menu(ctx, key, button)

    def _picture(self) -> Picture | None:
        """The front app's icon: from the table, else its own."""
        if not self.icon:
            return None
        path = _front.path()
        if path is None:
            return None
        if isinstance(self.icon, Mapping):
            name = os.path.basename(path.rstrip("/")).removesuffix(".app")
            if name in self.icon:
                return self.icon[name]
        if path not in self._own:
            self._own[path] = AppIcon(path)
        return self._own[path]


class AppMenu(Widget):
    """The menus of the app in front, as the macOS menu bar shows them.

    File, Edit, View, ... The Apple menu is left out (that is `AppleLogo`),
    and the app's own, its name (that is `AppName`). Clicking a title opens
    its menu under it, in the widget's `popup` style; picking an item does
    what it does in the app.

    Any app works: every app publishes its menu bar the same way. On an empty
    group macintile itself is in front, and it shows nothing (the last app's
    menus would act on windows hidden in another group); with
    `click_desktop_on_empty_group` in the config, it shows Finder's.

    Args:
        spacing: Room around each title, in points.
        **kwargs: The options every widget takes: see `Widget`.
    """

    anchor_piece = True
    update_interval = 0.5  # the front app's menus change without telling us

    def __init__(self, *, spacing: float = 7, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        if (
            isinstance(spacing, bool)
            or not isinstance(spacing, (int, float))
            or spacing < 0
        ):
            raise ValueError(f"AppMenu: bad spacing {spacing!r}")
        self.spacing = float(spacing)

    def poll(self) -> None:
        _front.refresh(again_after=REFRESH)

    def pieces(self, ctx: Context) -> list[Piece]:
        _front.refresh()  # the front app may have changed since the poll
        return [
            Piece(title, key=(_front.pid, i, title), pad=self.spacing)
            for i, title in enumerate(_front.titles)
            if i >= 2 and title  # past the Apple menu and the app's name
        ]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        _open_menu(ctx, key, button)
