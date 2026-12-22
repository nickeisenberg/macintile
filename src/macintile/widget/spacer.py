"""Empty room."""

from __future__ import annotations

from typing import Any

from macintile.widget.base import Widget


class Spacer(Widget):
    """Empty room.

    On a display with a camera notch (the menu bar hidden), the first
    stretching Spacer is where the notch goes: the widgets before it go left
    of the notch, the rest right of it.

    Args:
        length: Points wide. None: all the free room, shared with the other
            stretching widgets.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(self, length: float | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        if length is not None and (
            not isinstance(length, (int, float)) or length < 0
        ):
            raise ValueError(f"Spacer: bad length {length!r}")
        self.length = length
        self.stretch = length is None
