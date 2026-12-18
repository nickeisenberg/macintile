"""Volume: the output volume, like qtile's."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.popup import Entry, Item, Separator, Slider
from macintile.widget.base import (
    Context,
    Piece,
    Widget,
    check_format,
    icons_option,
    level_icon,
)
from macintile.widget.image import (
    icon,
    picture_option,
    render,
    size_option,
    text_option,
)

# What reads and sets the volume: ``macintile.native.volume``, which the
# bar (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None


def use_backend(backend: Any) -> None:
    global _backend
    _backend = backend


class Volume(Widget):
    """The output volume, every ``update_interval`` seconds. ``format``:
    ``{percent}`` the volume as 0..1 (``{percent:2.0%}`` shows "40%"),
    ``{icon}`` the one of ``icons`` for the volume (the volume cut into
    as many equal slices as there are icons, the quietest first; ""
    without ``icons``); ``mute_message`` while muted. (qtile's
    ``emoji_list`` puts the muted icon first; here it is
    ``mute_message``.) ``image``: an image file, drawn where ``{image}``
    is in ``format`` (given ``image``, ``format`` defaults to
    ``"{image}"``: the picture alone); ``mute_image`` likewise in
    ``mute_message``; both ``image_size`` points square (None: a bit
    taller than the text). Shows nothing for an output without a
    volume. A click opens a menu under it: a volume slider, mute, the
    outputs to play through, and the Sound settings."""

    def __init__(
        self,
        *,
        format: str | None = None,
        icons: Sequence[str] = (),
        mute_message: str | None = None,
        update_interval: float = 1.0,
        image: str | None = None,
        mute_image: str | None = None,
        image_size: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.image = picture_option("Volume", "image", image)
        self.mute_image = picture_option("Volume", "mute_image", mute_image)
        self.image_size = size_option("Volume", "image_size", image_size)
        if format is None:
            format = "{image}" if self.image else "vol {percent:2.0%}"
        if mute_message is None:
            mute_message = "{image}" if self.mute_image else "muted"
        self.format = text_option(
            "Volume",
            "format",
            check_format(
                "Volume", "format", format, percent=0.5, icon="x", image=""
            ),
            "image",
            self.image,
        )
        self.mute_message = text_option(
            "Volume",
            "mute_message",
            mute_message,
            "mute_image",
            self.mute_image,
            formatted=False,
        )
        self.icons = icons_option("Volume", "icons", icons)
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = _backend.status() if _backend is not None else None

    def pieces(self, ctx: Context) -> list[Piece]:
        s = self._status
        if s is None:
            return []
        if s.muted:
            return render(
                self.mute_message, icon(self, self.mute_image, self.image_size)
            )
        return render(
            self.format,
            icon(self, self.image, self.image_size),
            fields={
                "percent": s.percent,
                "icon": level_icon(self.icons, s.percent),
            },
        )

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1 and _backend is not None:
            ctx.wm.show_popup(self.menu(ctx.wm), self.popup)

    def menu(self, wm: Any) -> list[Entry]:
        b = _backend
        s = b.status()
        entries: list[Entry] = []
        if s is not None:
            entries += [
                Slider(s.percent, b.set_volume),
                Item("Mute", lambda: b.set_muted(not s.muted), s.muted),
                Separator(),
            ]
        outputs = b.outputs()
        if outputs:
            entries.append(Item("Output"))
            entries += [
                Item(o.name, _setter(b.set_output, o.device), o.current)
                for o in outputs
            ]
            entries.append(Separator())
        entries.append(
            Item("Sound Settings…", lambda: wm.open_settings("sound"))
        )
        return entries


def _setter(fn: Any, value: Any) -> Any:
    return lambda: fn(value)
