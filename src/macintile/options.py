"""Checks for the options of config objects that aren't widgets.

Popup styles and bar decorations: run as the config loads, so a mistake fails
there with the object's and the option's name.
"""

from __future__ import annotations

import math
from typing import Any

from macintile import color
from macintile.color import RGBA


def check_colour(owner: str, option: str, value: object) -> RGBA:
    """A colour option, checked as the config loads."""
    if not isinstance(value, str):
        raise ValueError(
            f'{owner}: {option} must be a colour like "#ff8800", not {value!r}'
        )
    try:
        return color.parse(value)
    except ValueError as e:
        raise ValueError(f"{owner}: {option}: {e}") from None


def check_choice(owner: str, option: str, value: object, choices: Any) -> None:
    if value not in choices:
        raise ValueError(
            f"{owner}: {option} must be one of "
            + ", ".join(repr(c) for c in choices)
            + f", not {value!r}"
        )


def check_number(
    owner: str,
    option: str,
    value: object,
    low: float = 0,
    whole: bool = False,
) -> None:
    """Check a number option.

    Args:
        owner: Who has the option, for the error.
        option: Its name, for the error.
        value: What it was given.
        low: The least it may be.
        whole: A count (of cells), not a fraction.

    Raises:
        ValueError: Not such a number.
    """
    kinds = (int,) if whole else (int, float)
    if (
        not isinstance(value, kinds)
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value < low
    ):
        what = "a whole number" if whole else "a number"
        raise ValueError(
            f"{owner}: {option} must be {what} of at least {low}, "
            f"not {value!r}"
        )


def check_font(owner: str, font: object, fontsize: object) -> None:
    if font is not None and not isinstance(font, str):
        raise ValueError(f"{owner}: font must be a name or None: {font!r}")
    check_number(owner, "fontsize", fontsize, 1)


def optional_colour(owner: str, option: str, value: object) -> RGBA | None:
    return None if value is None else check_colour(owner, option, value)
