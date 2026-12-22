"""Volume: the output volume, like qtile's."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.options import check_number
from macintile.popup import Entry, Item, Separator, Slider
from macintile.widget.base import (
    Context,
    Label,
    Piece,
    Widget,
    check_format,
    check_labels_format,
    default_size,
    format_pieces,
    label_option,
    labels_option,
    level,
    thresholds_option,
    to_pieces,
)

# What reads and sets the volume: ``macintile.native.volume``, which the
# bar (``bars``) hands in, so widgets stay free of macOS frameworks.
_backend: Any = None


def use_backend(backend: Any) -> None:
    """Set where the widget reads its state from.

    The bar sets the macOS one; the widget module itself imports no AppKit, so
    tests can pass a fake.
    """
    global _backend
    _backend = backend


class Volume(Widget):
    """The output volume.

    Shows nothing for an output without a volume. A click opens a menu under
    it: a volume slider, mute, the outputs to play through, and the Sound
    settings.

    Args:
        format: What it shows. Its fields: `{percent}`, the volume as 0..1
            (`{percent:2.0%}` shows "40%"), and `{icon}`, the one of `icons`
            for the volume ("" without `icons`).
        icons: `{icon}` by the volume, quietest first. Each is a `Label`: a
            string, a `Text` or a `Picture`.
        thresholds: Where each of `icons` but the first starts, 0..1. None:
            equal slices.
        mute_message: Shown in place of `format` while muted: a `Label`.
            (qtile's `emoji_list` puts the muted icon first; here it is
            `mute_message`.)
        update_interval: Seconds between updates.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        *,
        format: str = "vol {percent:2.0%}",
        icons: Sequence[Label] = (),
        thresholds: Sequence[float] | None = None,
        mute_message: Label = "muted",
        update_interval: float = 1.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.icons = labels_option("Volume", "icons", icons)
        self.thresholds = thresholds_option(
            "Volume", "thresholds", thresholds, self.icons
        )
        self.mute_message = label_option(
            "Volume", "mute_message", mute_message
        )
        self.format = check_labels_format(
            "Volume",
            "format",
            check_format("Volume", "format", format, percent=0.5, icon="x"),
            {"icon": self.icons},
        )
        check_number("Volume", "update_interval", update_interval)
        self.update_interval = update_interval
        self._status: Any = None

    def poll(self) -> None:
        self._status = _backend.status() if _backend is not None else None

    def pieces(self, ctx: Context) -> list[Piece]:
        s = self._status
        if s is None:
            return []
        if s.muted:
            return to_pieces(self.mute_message, default_size(self))
        return format_pieces(
            self.format,
            {
                "percent": s.percent,
                "icon": level(self.icons, s.percent, self.thresholds),
            },
            default_size(self),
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
