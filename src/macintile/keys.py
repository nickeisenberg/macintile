"""Key name / modifier parsing (US ANSI layout virtual key codes)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

# CGEventFlags masks
SHIFT = 1 << 17
CONTROL = 1 << 18
ALT = 1 << 19
CMD = 1 << 20
MOD_MASK = SHIFT | CONTROL | ALT | CMD

MODIFIERS = {
    "shift": SHIFT,
    "control": CONTROL,
    "ctrl": CONTROL,
    "mod1": ALT,
    "alt": ALT,
    "option": ALT,
    "mod4": CMD,
    "cmd": CMD,
    "command": CMD,
    "super": CMD,
}

KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9,
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "equal": 24, "9": 25,
    "7": 26, "minus": 27, "8": 28, "0": 29, "bracketright": 30, "o": 31, "u": 32,
    "bracketleft": 33, "i": 34, "p": 35, "return": 36, "l": 37, "j": 38,
    "apostrophe": 39, "k": 40, "semicolon": 41, "backslash": 42, "comma": 43,
    "slash": 44, "n": 45, "m": 46, "period": 47, "tab": 48, "space": 49,
    "grave": 50, "backspace": 51, "escape": 53,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98,
    "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111,
    "left": 123, "right": 124, "down": 125, "up": 126,
}  # fmt: skip

_ALIASES = {
    "enter": "return",
    "esc": "escape",
    "delete": "backspace",
    "-": "minus",
    "=": "equal",
    "[": "bracketleft",
    "]": "bracketright",
    ";": "semicolon",
    "'": "apostrophe",
    ",": "comma",
    ".": "period",
    "/": "slash",
    "\\": "backslash",
    "`": "grave",
}


def keycode(name: str) -> int:
    """The macOS keycode of a key name (`"a"`, `"Return"`, `"space"`).

    Raises:
        ValueError: An unknown name.
    """
    n = name.lower()
    n = _ALIASES.get(n, n)
    if n not in KEYCODES:
        raise ValueError(f"unknown key {name!r}")
    return KEYCODES[n]


def modmask(modifiers: Iterable[str]) -> int:
    """The modifier flags of modifier names (`"mod1"`, `"shift"`, ...).

    Raises:
        ValueError: An unknown name.
    """
    mask = 0
    for m in modifiers:
        if m.lower() not in MODIFIERS:
            raise ValueError(f"unknown modifier {m!r}")
        mask |= MODIFIERS[m.lower()]
    return mask


# how macOS's menus write a key; one not here is its name's character
_SIGNS = {
    "return": "\u21a9",
    "tab": "\u21e5",
    "space": "Space",
    "backspace": "\u232b",
    "escape": "\u238b",
    "left": "\u2190",
    "right": "\u2192",
    "down": "\u2193",
    "up": "\u2191",
}
_MODIFIER_SIGNS = (
    (CONTROL, "\u2303"),
    (ALT, "\u2325"),
    (SHIFT, "\u21e7"),
    (CMD, "\u2318"),
)


def shortcut(modifiers: Iterable[str], key: str) -> str:
    """A key as macOS's menus write it: `\u2325\u21e7H` for alt, shift and h.

    Raises:
        ValueError: An unknown name.
    """
    keycode(key)
    name = _ALIASES.get(key.lower(), key.lower())
    sign = _SIGNS.get(name)
    if sign is None:
        characters = {v: k for k, v in _ALIASES.items() if len(k) == 1}
        sign = characters.get(name, name).upper()
    mask = modmask(modifiers)
    return "".join(s for m, s in _MODIFIER_SIGNS if mask & m) + sign


def parse(modifiers: Sequence[str], key: str) -> tuple[int, int]:
    """A key and its modifiers as (keycode, modifier mask), as keys are matched."""
    return keycode(key), modmask(modifiers)
