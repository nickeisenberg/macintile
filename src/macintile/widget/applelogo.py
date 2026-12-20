"""The Apple logo, which opens the Apple menu."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.popup import AppleMenu
from macintile.widget.base import Label
from macintile.widget.menu import Menu


class AppleLogo(Menu):
    """The Apple logo; a click opens the Apple menu (About This Mac,
    System Settings, Sleep, ...) under it, as the logo in the menu bar
    does: a ``Menu`` of ``AppleMenu()``. ``text``: what it shows (U+F8FF,
    the logo in Apple's fonts): a ``Label`` (a string, a ``Text`` or a
    ``Picture``) or a list of them, e.g. a Start button,
    ``[Picture("flag.png"), " Start"]``: one widget, so its menu opens
    under the whole of it."""

    def __init__(
        self, text: Label | Sequence[Label] = "\uf8ff", **kwargs: Any
    ) -> None:
        super().__init__(text, entries=AppleMenu(), **kwargs)
