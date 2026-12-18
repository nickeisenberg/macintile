"""The Apple logo, which opens the Apple menu."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Context, Piece, Widget
from macintile.widget.image import (
    icon,
    picture_option,
    render,
    size_option,
    text_option,
)


class AppleLogo(Widget):
    """The Apple logo; a click opens the Apple menu (About This Mac,
    System Settings, Sleep, ...) under it, as the logo in the menu bar
    does. ``text``: what it shows (U+F8FF, the logo in Apple's fonts).
    ``image``: an image file drawn where ``{image}`` is in ``text``
    (given ``image``, ``text`` defaults to ``"{image}"``), e.g. a Start
    button: ``AppleLogo(text="{image} Start", image="flag.png")``, one
    widget, so its menu opens under the whole of it; ``image_size``
    points square (None: a bit taller than the text)."""

    def __init__(
        self,
        text: str | None = None,
        *,
        image: str | None = None,
        image_size: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.image = picture_option("AppleLogo", "image", image)
        self.image_size = size_option("AppleLogo", "image_size", image_size)
        if text is None:
            text = "{image}" if self.image else ""
        self.text = text_option(
            "AppleLogo",
            "text",
            str(text),
            "image",
            self.image,
            formatted=False,
        )

    def pieces(self, ctx: Context) -> list[Piece]:
        return render(self.text, icon(self, self.image, self.image_size))

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button == 1:
            ctx.wm.open_apple_menu()
