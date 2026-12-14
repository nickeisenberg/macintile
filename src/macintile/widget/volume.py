"""Volume: the output volume, like qtile's."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import (
    CONTROL_CENTER,
    Context,
    Piece,
    Widget,
    check_format,
)

# What reads the volume: ``macintile.native.volume``, which the bar
# (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None

# the system's sound menu: Control Center's icon in the menu bar
SOUND_ITEM = "com.apple.menuextra.sound"


def use_backend(backend: Any) -> None:
    global _backend
    _backend = backend


class Volume(Widget):
    """The output volume, every ``update_interval`` seconds. ``format``:
    ``{percent}`` the volume as 0..1 (``{percent:2.0%}`` shows "40%");
    ``mute_message`` while muted. Shows nothing for an output without a
    volume. A click opens the system's sound menu under it, as the sound
    icon in the menu bar does (with that icon on in Control Center's
    settings)."""

    def __init__(
        self,
        *,
        format: str = "vol {percent:2.0%}",
        mute_message: str = "muted",
        update_interval: float = 1.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.format = check_format("Volume", "format", format, percent=0.5)
        self.mute_message = mute_message
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = _backend.status() if _backend is not None else None

    def pieces(self, ctx: Context) -> list[Piece]:
        s = self._status
        if s is None:
            return []
        if s.muted:
            return [Piece(self.mute_message)]
        return [Piece(self.format.format(percent=s.percent))]

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_menu_bar_item(CONTROL_CENTER, SOUND_ITEM)
