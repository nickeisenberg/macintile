"""Colours given in the config, as qtile writes them.

`"#ff8800"`, `"ff8800"`, `"#f80"`, or with alpha, `"#ff880080"`.
"""

from __future__ import annotations

from collections.abc import Sequence

RGBA = tuple[float, float, float, float]  # each 0..1


def parse(color: str | Sequence[str]) -> RGBA:
    """`color` as RGBA.

    A list (a qtile gradient) gives its first colour. Raises ValueError for
    anything else.
    """
    if not isinstance(color, str):
        if not color:
            raise ValueError("empty colour list")
        color = color[0]
    digits = color.removeprefix("#")
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    if len(digits) == 6:
        digits += "ff"
    if len(digits) != 8:
        raise ValueError(f"not a colour: {color!r}")
    try:
        r, g, b, a = (int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4, 6))
    except ValueError:
        raise ValueError(f"not a colour: {color!r}") from None
    return (r, g, b, a)
