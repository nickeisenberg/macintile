"""A menu of System Settings pages."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.popup import Entry, Item, Separator
from macintile.widget.base import (
    Context,
    Label,
    Piece,
    Widget,
    content_option,
    default_size,
    to_pieces,
)


class ControlCenter(Widget):
    """A system menu.

    A click opens a menu under it of System Settings pages: Wi-Fi, Bluetooth,
    Sound, Displays, Focus, Battery, Control Center.

    Args:
        text: What it shows: a `Label` (a string, a `Text` or a `Picture`) or
            a list of them.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self, text: Label | Sequence[Label] = "\u2630", **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.text = content_option("ControlCenter", "text", text)

    def pieces(self, ctx: Context) -> list[Piece]:
        return to_pieces(self.text, default_size(self))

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
