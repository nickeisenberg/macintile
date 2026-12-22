"""The Apple logo, which opens the Apple menu."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.popup import AppleMenu
from macintile.widget.base import Context, Label
from macintile.widget.menu import Menu


class AppleLogo(Menu):
    """The Apple logo; a click opens the Apple menu under it.

    The Apple menu (About This Mac, System Settings, Sleep, ...) is a `Menu`
    of `AppleMenu()`, as the logo in the menu bar opens. When it can't be
    read, the click opens the real one.

    Args:
        text: What it shows: a `Label` (a string, a `Text` or a `Picture`) or
            a list of them, e.g. a Start button,
            `[Picture("flag.png"), " Start"]`: one widget, so its menu opens
            under the whole of it. Default U+F8FF, the logo in Apple's fonts.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self, text: Label | Sequence[Label] = "\uf8ff", **kwargs: Any
    ) -> None:
        self._apple = AppleMenu()
        super().__init__(text, entries=self._apple, **kwargs)

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button != 1:
            return
        lines = self._apple()
        if lines:
            ctx.wm.show_popup(lines, self.popup)
        else:  # nothing could be read (an app that fills it as it opens)
            ctx.wm.open_apple_menu()  # the real one
