"""The widget base class: what a bar asks of a widget.

A widget turns the window manager's state into ``Piece`` s of text, each in
its own colour (and optionally on its own background), and handles clicks
on them. Widgets know nothing of AppKit: the bar measures and draws the
pieces (``bar.layout``, ``native.bar``), so widgets can be tested alone.

A widget that changes on its own (a clock, a polled value) sets
``update_interval``: the bar calls ``poll`` that often and redraws. A
widget whose poll finishes later (in a thread) sets ``changed`` when it
has something new. The rest are redrawn whenever macintile's state
changes.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple

from macintile import color
from macintile.color import RGBA
from macintile.decoration import Decoration
from macintile.popupstyle import PopupStyle

log = logging.getLogger(__name__)

# Options any widget takes, which ``widget_defaults`` in the config may set.
STYLE_DEFAULTS: dict[str, Any] = {
    "font": None,  # a font name, e.g. "Menlo"; None: the system font
    "fontsize": 13,
    "foreground": "#ffffff",
    "background": None,  # None: the bar's
    "padding": 6,  # points left and right of the widget's text
    "popup": None,  # how its popup menu looks; None: the macOS menu
    "decorations": (),  # drawn behind it (macintile.decoration)
}


class Icon(NamedTuple):
    """A picture for the bar to draw, ``size`` points square: ``kind``
    "file" (``value`` an image file's path: png, icns, pdf, svg, ...),
    "app" (an app's own icon: ``value`` its name, bundle id or .app
    path) or "symbol" (an SF Symbol's name, drawn in ``color``);
    ``alpha``: how opaque, 0..1 (a VPN that is off: faded)."""

    kind: str
    value: str
    size: float
    color: RGBA | None = None
    alpha: float = 1.0


class Piece(NamedTuple):
    """A run of text in a widget. ``color`` None: the widget's
    foreground; ``background`` None: none of its own; ``key``: what a
    click on it means to its widget (a group's name, ...); ``pad``:
    points of room left and right of the text, inside its background;
    ``bold``: in the bold version of the widget's font; ``image``: an
    ``Icon`` drawn in place of the text (which is then only its name)."""

    text: str
    color: RGBA | None = None
    background: RGBA | None = None
    key: Any = None
    pad: float = 0
    bold: bool = False
    image: Icon | None = None


class Text:
    """Text with its own colours, for a function to return to the bar
    (``GenPollText``): ``Text("online", color="#7ec27e")``. ``color`` None:
    the widget's foreground; ``background`` None: none of its own.
    Colours are ``"#rrggbb"``, ``"#rgb"`` or ``"#rrggbbaa"``; a bad one
    fails here, where the Text is made."""

    def __init__(
        self,
        text: str,
        *,
        color: str | None = None,
        background: str | None = None,
    ) -> None:
        self.text = str(text)
        self.color = optional_colour("Text", "color", color)
        self.background = optional_colour("Text", "background", background)

    def piece(self) -> Piece:
        return Piece(self.text, self.color, self.background)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Text) and (
            (self.text, self.color, self.background)
            == (other.text, other.color, other.background)
        )

    def __hash__(self) -> int:
        return hash((self.text, self.color, self.background))

    def __repr__(self) -> str:
        return f"Text({self.text!r})"


def to_pieces(value: object) -> list[Piece]:
    """What a function gave the bar, as pieces: a string, a ``Text``, a
    list of those, or None (nothing). Anything else raises TypeError."""
    if value is None:
        return []
    if isinstance(value, str):
        return [Piece(value)] if value else []
    if isinstance(value, Text):
        return [value.piece()] if value.text else []
    if isinstance(value, (list, tuple)):
        return [p for v in value for p in to_pieces(v)]
    raise TypeError(
        f"expected a string, a Text or a list of them, not {value!r}"
    )


@dataclass
class Context:
    """What a widget draws from: the bar's screen and the window
    manager's state. ``wm`` runs clicks."""

    wm: Any
    screen: Any  # macintile.screen.Screen
    screens: Sequence[Any]
    groups: Sequence[Any]
    focused_screen: Any  # the screen with focus
    # on a click: where the clicked widget is (a geometry.Rect, in screen
    # coordinates), for a menu to open under it
    anchor: Any = None


Callback = Callable[[Any], Any]  # a lazy command, or fn(wm)


class Widget:
    """Options every widget takes: ``font``, ``fontsize``, ``foreground``,
    ``background``, ``padding``, ``popup``, ``decorations`` (unset ones
    come from ``widget_defaults``) and ``mouse_callbacks``, e.g.
    ``{"Button1": lazy.spawn("...")}`` (Button1 left, Button2 middle,
    Button3 right), which run in place of the widget's own click.

    ``popup``: how the widget's popup menu looks, a style from
    ``macintile.popupstyle`` (``TerminalStyle(...)``, ...); None: the
    standard macOS menu. ``decorations``: what is drawn behind it, from
    ``macintile.decoration`` (``Pill(...)``, ``Powerline(...)``)."""

    stretch = False  # takes the bar's free room (WindowName, Spacer)
    # a click's menu opens under the clicked piece, not the whole widget
    anchor_piece = False
    update_interval: float | None = None  # seconds between polls
    changed = False  # set by a poll that finished on its own: redraw

    def __init__(
        self,
        *,
        font: str | None = None,
        fontsize: float | None = None,
        foreground: str | None = None,
        background: str | None = None,
        padding: float | None = None,
        popup: PopupStyle | None = None,
        decorations: Sequence[Decoration] | None = None,
        mouse_callbacks: dict[str, Callback] | None = None,
    ) -> None:
        self._given: dict[str, Any] = {
            k: v
            for k, v in (
                ("font", font),
                ("fontsize", fontsize),
                ("foreground", foreground),
                ("background", background),
                ("padding", padding),
                ("popup", popup),
                ("decorations", decorations),
            )
            if v is not None
        }
        self.mouse_callbacks = dict(mouse_callbacks or {})
        for name in self.mouse_callbacks:
            if name not in ("Button1", "Button2", "Button3"):
                raise ValueError(
                    f"{type(self).__name__}: mouse_callbacks: unknown button "
                    f"{name!r} (Button1, Button2 or Button3)"
                )
        self.configure({})

    def configure(self, defaults: dict[str, Any]) -> None:
        """Settle the style options: given ones, else ``defaults`` (the
        config's ``widget_defaults``), else the built-in ones."""
        unknown = set(defaults) - set(STYLE_DEFAULTS)
        if unknown:
            raise ValueError(
                "widget_defaults: unknown option(s) "
                + ", ".join(sorted(unknown))
                + " (font, fontsize, foreground, background, padding, popup,"
                + " decorations)"
            )
        opts = {**STYLE_DEFAULTS, **defaults, **self._given}
        name = type(self).__name__
        self.font: str | None = opts["font"]
        self.fontsize: float = opts["fontsize"]
        self.padding: float = opts["padding"]
        if opts["popup"] is not None and not isinstance(
            opts["popup"], PopupStyle
        ):
            raise ValueError(
                f"{name}: popup must be a style from macintile.popupstyle "
                f"(TerminalStyle(), ...), not {opts['popup']!r}"
            )
        self.popup: PopupStyle | None = opts["popup"]
        decorations = opts["decorations"]
        if not isinstance(decorations, (list, tuple)) or not all(
            isinstance(d, Decoration) for d in decorations
        ):
            raise ValueError(
                f"{name}: decorations must be a list of decorations from "
                f"macintile.decoration (Pill(), ...), not {decorations!r}"
            )
        self.decorations: tuple[Decoration, ...] = tuple(decorations)
        self.foreground: RGBA = colour_option(
            name, "foreground", opts["foreground"]
        )
        self.background: RGBA | None = (
            None
            if opts["background"] is None
            else colour_option(name, "background", opts["background"])
        )

    # -- what subclasses implement ------------------------------------------

    def pieces(self, ctx: Context) -> list[Piece]:
        """The widget's text, now."""
        return []

    def poll(self) -> None:
        """Fetch what ``pieces`` shows, every ``update_interval`` seconds
        (slow work goes here, not in ``pieces``, which runs on every
        redraw)."""

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        """A click on the widget: ``key`` is the clicked piece's (None
        between pieces), ``button`` 1 left, 2 middle, 3 right."""

    # -- used by the bar ----------------------------------------------------

    def click(self, ctx: Context, key: Any, button: int) -> None:
        cb = self.mouse_callbacks.get(f"Button{button}")
        if cb is not None:
            cb(ctx.wm)
        else:
            self.button_press(ctx, key, button)

    def safe_pieces(self, ctx: Context) -> list[Piece]:
        """``pieces``, or a "!" if it fails (logged), so one broken widget
        does not take the bar down."""
        try:
            return self.pieces(ctx)
        except Exception:
            log.exception("%s failed to draw", type(self).__name__)
            return [Piece("!")]

    def __repr__(self) -> str:
        return f"<{type(self).__name__}>"


def colour_option(widget: str, option: str, value: object) -> RGBA:
    """A widget's colour option, checked as the config loads."""
    if not isinstance(value, str):
        raise ValueError(
            f'{widget}: {option} must be a colour like "#ff8800", '
            f"not {value!r}"
        )
    try:
        return color.parse(value)
    except ValueError as e:
        raise ValueError(f"{widget}: {option}: {e}") from None


def optional_colour(widget: str, option: str, value: object) -> RGBA | None:
    return None if value is None else colour_option(widget, option, value)


def icons_option(widget: str, option: str, value: object) -> tuple[str, ...]:
    """A list of icons (any text), lowest level first, checked as the
    config loads; for ``level_icon``."""
    if isinstance(value, str) or not isinstance(value, Sequence):
        raise ValueError(
            f"{widget}: {option} must be a list of strings, "
            f"lowest level first: {value!r}"
        )
    for icon in value:
        if not isinstance(icon, str):
            raise ValueError(f"{widget}: {option}: not a string: {icon!r}")
    return tuple(value)


def level_icon(icons: Sequence[str], fraction: float) -> str:
    """The icon for ``fraction`` (0..1): 0..1 cut into as many equal
    slices as there are ``icons``, the lowest first (4 icons: below 25%,
    below 50%, below 75%, the rest). "" with no icons."""
    if not icons:
        return ""
    n = len(icons)
    return icons[max(0, min(n - 1, int(fraction * n)))]


def check_format(widget: str, option: str, fmt: object, **fields: Any) -> str:
    """A format option, checked by formatting it once with ``fields``."""
    if not isinstance(fmt, str):
        raise ValueError(f"{widget}: {option} must be a string: {fmt!r}")
    try:
        fmt.format(*fields.values(), **fields)
    except (IndexError, KeyError, ValueError, AttributeError) as e:
        raise ValueError(f"{widget}: bad {option} {fmt!r}: {e}") from None
    return fmt
