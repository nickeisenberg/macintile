"""The widget base class: what a bar asks of a widget.

A widget turns the window manager's state into `Piece` s of text, each in
its own colour (and optionally on its own background), and handles clicks
on them. Widgets know nothing of AppKit: the bar measures and draws the
pieces (`bar.layout`, `native.bar`), so widgets can be tested alone.

A widget that changes on its own (a clock, a polled value) sets
`update_interval`: the bar calls `poll` that often and redraws. A
widget whose poll finishes later (in a thread) sets `changed` when it
has something new. The rest are redrawn whenever macintile's state
changes.
"""

from __future__ import annotations

import copy
import logging
import math
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from string import Formatter
from typing import Any, NamedTuple

from macintile import color, paths
from macintile.color import RGBA
from macintile.decoration import Decoration
from macintile.options import check_font, check_number
from macintile.popupstyle import PopupStyle

log = logging.getLogger(__name__)

# Options any widget takes, which `widget_defaults` in the config may set.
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
    """A picture for the bar to draw.

    Attributes:
        kind: "file", "app", "path" or "symbol".
        value: For "file", an image file's path (png, icns, pdf, svg, ...); for
            "app", an app's name, bundle id or .app path (its own icon); for
            "path", a file or folder's path (Finder's icon for it); for
            "symbol", an SF Symbol's name.
        size: Points square.
        color: A symbol's colour.
        alpha: How opaque, 0..1 (a VPN that is off: faded).
        pixelated: Scaled without smoothing (pixel art stays sharp).
    """

    kind: str
    value: str
    size: float
    color: RGBA | None = None
    alpha: float = 1.0
    pixelated: bool = False


class Piece(NamedTuple):
    """A run of text in a widget.

    Attributes:
        text: The text (only its name, with an `image`).
        color: Its colour. None: the widget's foreground.
        background: Its background. None: none of its own.
        key: What a click on it means to its widget (a group's name, ...).
        pad: Points of room left and right of the text, inside its background.
        bold: In the bold version of the widget's font.
        image: An `Icon` drawn in place of the text.
    """

    text: str
    color: RGBA | None = None
    background: RGBA | None = None
    key: Any = None
    pad: float = 0
    bold: bool = False
    image: Icon | None = None


class Text:
    """Text with its own colours, wherever a widget shows a `Label`.

    A function can return it to the bar (`GenPollText`):
    `Text("online", color="#7ec27e")`. Colours are `"#rrggbb"`, `"#rgb"` or
    `"#rrggbbaa"`; a bad one fails here, where the Text is made.

    Args:
        text: The text.
        color: Its colour. None: the widget's `foreground`.
        background: Its background colour. None: none of its own.
    """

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


class Picture:
    """An image file, shown wherever a widget shows a `Label`.

    Also a menu line's `icon`. A bad one fails here, where the Picture is
    made. `AppIcon`, `FileIcon` and `Symbol` are pictures too.

    Example:
        `Picture("~/icons/battery.png", size=20)`

    Args:
        path: The image file: png, icns, pdf, svg, ... `~` is expanded; a
            relative path is from the config's folder.
        size: Points square. None: a bit taller than the widget's text; in a
            menu, the style's `icon_size`.
        alpha: How opaque, 0..1.
        pixelated: Scale it without smoothing, so pixel art (old icons) stays
            sharp.
    """

    kind = "file"  # the Icon kind it draws as

    def __init__(
        self,
        path: str,
        *,
        size: float | None = None,
        alpha: float = 1.0,
        pixelated: bool = False,
    ) -> None:
        self._check(path, size, alpha)
        self.path = paths.resolve(path)
        self.size = None if size is None else float(size)
        self.alpha = float(alpha)
        self.pixelated = bool(pixelated)
        self.color: RGBA | None = None

    def _check(self, value: object, size: object, alpha: object) -> None:
        name = type(self).__name__
        if not isinstance(value, str) or not value:
            what = {
                "file": "an image file",
                "app": "an app's name, bundle id or path",
                "path": "a file or folder",
                "symbol": "an SF Symbol's name",
            }[self.kind]
            raise ValueError(f"{name}: must be {what}: {value!r}")
        if size is not None and (
            isinstance(size, bool)
            or not isinstance(size, (int, float))
            or not math.isfinite(size)
            or size <= 0
        ):
            raise ValueError(
                f"{name}: size must be a positive number: {size!r}"
            )
        if (
            isinstance(alpha, bool)
            or not isinstance(alpha, (int, float))
            or not 0 <= alpha <= 1
        ):
            raise ValueError(f"{name}: alpha must be 0..1: {alpha!r}")

    def faded(self, alpha: float) -> Picture:
        """This picture, `alpha` times as opaque."""
        out = copy.copy(self)
        out.alpha = self.alpha * alpha
        return out

    def icon(self, size: float) -> Icon:
        """What to draw, `size` points square unless it has its own."""
        side = self.size if self.size is not None else size
        return Icon(
            self.kind, self.path, side, self.color, self.alpha, self.pixelated
        )

    def piece(self, default_size: float) -> Piece:
        return Piece(self.path, image=self.icon(default_size))

    def _key(self) -> tuple[Any, ...]:
        return (
            type(self),
            self.path,
            self.size,
            self.alpha,
            self.pixelated,
            self.color,
        )

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Picture) and self._key() == other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.path!r})"


class AppIcon(Picture):
    """An app's own icon, as a `Picture`.

    Example:
        `AppIcon("Safari")`

    Args:
        app: The app: its name, bundle id ("com.apple.Safari") or path
            ("/Applications/Safari.app").
        size: Points square, as `Picture`'s.
        alpha: How opaque, 0..1.
        pixelated: Scale it without smoothing.
    """

    kind = "app"

    def __init__(
        self,
        app: str,
        *,
        size: float | None = None,
        alpha: float = 1.0,
        pixelated: bool = False,
    ) -> None:
        self._check(app, size, alpha)
        self.path = app
        self.size = None if size is None else float(size)
        self.alpha = float(alpha)
        self.pixelated = bool(pixelated)
        self.color = None


class FileIcon(Picture):
    """The icon Finder shows for a file or folder, as a `Picture`.

    A document's icon by its type, a folder's, an app's.

    Example:
        `FileIcon("~/notes.txt")`

    Args:
        path: The file or folder. `~` is expanded.
        size: Points square, as `Picture`'s.
        alpha: How opaque, 0..1.
        pixelated: Scale it without smoothing.
    """

    kind = "path"

    def __init__(
        self,
        path: str,
        *,
        size: float | None = None,
        alpha: float = 1.0,
        pixelated: bool = False,
    ) -> None:
        super().__init__(path, size=size, alpha=alpha, pixelated=pixelated)


class Symbol(Picture):
    """An SF Symbol, as a `Picture`.

    Example:
        `Symbol("wifi")`

    Args:
        name: The symbol's name, as the SF Symbols app shows it.
        color: Its colour: "#rrggbb", "#rgb" or "#rrggbbaa". None: black.
        size: Points square, as `Picture`'s.
        alpha: How opaque, 0..1.
    """

    kind = "symbol"

    def __init__(
        self,
        name: str,
        *,
        color: str | None = None,
        size: float | None = None,
        alpha: float = 1.0,
    ) -> None:
        self._check(name, size, alpha)
        self.path = name
        self.size = None if size is None else float(size)
        self.alpha = float(alpha)
        self.pixelated = False
        self.color = optional_colour("Symbol", "color", color)


# What a widget shows in one place: text, text in its own colours, or a
# picture.
Label = str | Text | Picture


def to_pieces(value: object, default_size: float = 16.0) -> list[Piece]:
    """What a widget shows, as pieces.

    Args:
        value: A `Label` (a string, a `Text` or a `Picture`), a list of them,
            or None (nothing).
        default_size: The size of a Picture without one, in points.

    Raises:
        TypeError: Anything else.
    """
    if value is None:
        return []
    if isinstance(value, str):
        return [Piece(value)] if value else []
    if isinstance(value, Text):
        return [value.piece()] if value.text else []
    if isinstance(value, Picture):
        return [value.piece(default_size)]
    if isinstance(value, (list, tuple)):
        return [p for v in value for p in to_pieces(v, default_size)]
    raise TypeError(
        "expected a string, a Text, a Picture or a list of them, "
        f"not {value!r}"
    )


@dataclass
class Context:
    """What a widget draws from: its screen and the window manager's state.

    Attributes:
        wm: The window manager, which runs clicks.
        screen: The bar's screen.
        screens: Every screen.
        groups: Every group.
        focused_screen: The screen with focus.
        anchor: On a click, where the clicked widget is (in screen
            coordinates), for a menu to open under it.
    """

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
    """The base of every widget: the options they all take.

    Options left unset come from the config's `widget_defaults`, then from
    these defaults.

    Args:
        font: A font name, e.g. "Menlo". None: the system font.
        fontsize: Points. Default 13.
        foreground: The text colour. Default "#ffffff".
        background: The widget's background colour. None: the bar's.
        padding: Points left and right of the widget's text. Default 6.
        popup: How the widget's popup menu looks: a style from
            `macintile.popupstyle`, e.g. `TerminalStyle(...)`. None: the
            standard macOS menu.
        decorations: What is drawn behind it, from `macintile.decoration`,
            e.g. `[Pill(...)]`.
        mouse_callbacks: What a click runs, in place of the widget's own,
            e.g. `{"Button1": lazy.spawn("...")}`. Button1 is the left
            button, Button2 the middle, Button3 the right.
    """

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
        """Settle the style options.

        Each is the widget's own, else the default given here, else the
        built-in one.

        Args:
            defaults: The config's `widget_defaults`.
        """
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
        check_font(name, opts["font"], opts["fontsize"])
        check_number(name, "padding", opts["padding"])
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
        """Fetch what `pieces` shows, every `update_interval` seconds.

        Slow work goes here, not in `pieces`, which runs on every redraw.
        """

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        """A click on the widget.

        Args:
            ctx: What the widget draws from.
            key: The clicked piece's `key`. None: between pieces.
            button: 1 left, 2 middle, 3 right.
        """

    # -- used by the bar ----------------------------------------------------

    def click(self, ctx: Context, key: Any, button: int) -> None:
        cb = self.mouse_callbacks.get(f"Button{button}")
        if cb is not None:
            cb(ctx.wm)
        else:
            self.button_press(ctx, key, button)

    def safe_pieces(self, ctx: Context) -> list[Piece]:
        """`pieces`, or a "!" if it fails (logged).

        So one broken widget does not take the bar down.
        """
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


def default_size(w: Widget) -> float:
    """A picture's size when none is given.

    A bit taller than the widget's text.
    """
    return round(w.fontsize * 1.25)


def label_option(widget: str, option: str, value: object) -> Label:
    """A `Label` option, checked as the config loads.

    A string, a `Text` or a `Picture`.
    """
    if not isinstance(value, (str, Text, Picture)):
        raise ValueError(
            f"{widget}: {option} must be a string, a Text or a Picture: "
            f"{value!r}"
        )
    return value


def labels_option(
    widget: str, option: str, value: object
) -> tuple[Label, ...]:
    """A list of `Label`s, checked as the config loads.

    Lowest level first (`icons`).
    """
    if isinstance(value, (str, Text, Picture)) or not isinstance(
        value, Sequence
    ):
        raise ValueError(
            f"{widget}: {option} must be a list (strings, Texts or "
            f"Pictures), lowest level first: {value!r}"
        )
    return tuple(label_option(widget, option, v) for v in value)


def content_option(
    widget: str, option: str, value: object
) -> Label | tuple[Label, ...]:
    """What a widget shows as it is.

    A `Label` or a list of them (a picture, then text, ...), checked as the
    config loads.
    """
    if isinstance(value, (list, tuple)):
        return tuple(label_option(widget, option, v) for v in value)
    return label_option(widget, option, value)


def thresholds_option(
    widget: str, option: str, value: object, icons: Sequence[Any]
) -> tuple[float, ...] | None:
    """Check a `thresholds` option as the config loads.

    Args:
        widget: The widget, for the error.
        option: The option's name, for the error.
        value: Where each of `icons` but the first starts: 0..1, rising, one
            fewer than `icons`. None: equal slices.
        icons: The widget's icons.

    Raises:
        ValueError: Not such a list.
    """
    if value is None:
        return None
    if isinstance(value, str) or not isinstance(value, Sequence):
        raise ValueError(
            f"{widget}: {option} must be a list of numbers 0..1: {value!r}"
        )
    out = []
    for v in value:
        if (
            isinstance(v, bool)
            or not isinstance(v, (int, float))
            or not 0 < v < 1
        ):
            raise ValueError(
                f"{widget}: {option}: {v!r} is not a number between 0 and 1"
            )
        out.append(float(v))
    if any(b <= a for a, b in pairwise(out)):
        raise ValueError(f"{widget}: {option} must rise: {list(value)!r}")
    if len(out) != max(0, len(icons) - 1):
        raise ValueError(
            f"{widget}: {option} has {len(out)} value(s); {len(icons)} "
            f"icons need {max(0, len(icons) - 1)}, where each but the "
            "first starts"
        )
    return tuple(out)


def level(
    icons: Sequence[Label],
    fraction: float,
    thresholds: Sequence[float] | None = None,
) -> Label:
    """The icon for a level, 0..1.

    Args:
        icons: The icons, the lowest first.
        fraction: The level.
        thresholds: Where each icon but the first starts. None: 0..1 cut into
            equal slices (4 icons: below 25%, below 50%, below 75%, the rest).

    Returns:
        "" with no icons.
    """
    if not icons:
        return ""
    if thresholds is None:
        n = len(icons)
        return icons[max(0, min(n - 1, int(fraction * n)))]
    return icons[bisect_right(thresholds, fraction)]


def check_labels_format(
    widget: str,
    option: str,
    fmt: str,
    labels: dict[str, Sequence[Label]],
) -> str:
    """Check a format option against the `Label`s its fields may hold.

    A field that may hold a Text or a Picture can't take a format spec or
    conversion (`{char:>3}`): it is not text to pad.

    Args:
        widget: The widget, for the error.
        option: The option's name, for the error.
        fmt: The format, already checked (`check_format`).
        labels: What each field may hold.

    Raises:
        ValueError: A spec or conversion on such a field.
    """
    for _, name, spec, conversion in Formatter().parse(fmt):
        if name is None or not (spec or conversion):
            continue
        held = labels.get(name, ())
        if any(not isinstance(v, str) for v in held):
            raise ValueError(
                f"{widget}: {option} {fmt!r}: {{{name}}} may hold a Text or "
                "a Picture, which take no format spec"
            )
    return fmt


def format_pieces(
    fmt: str,
    fields: dict[str, Any],
    default_size: float,
) -> list[Piece]:
    """A format filled in, as pieces.

    A field holding a `Text` or a `Picture` becomes its own piece, where the
    field is; the text around it the widget's own. Built from the format's
    parts, so no field's text (a network's name) can be taken for anything but
    text.

    Args:
        fmt: The format.
        fields: Its fields' values.
        default_size: The size of a Picture without one, in points.
    """
    f = Formatter()
    out: list[Piece] = []
    text = ""
    for literal, name, spec, conversion in f.parse(fmt):
        text += literal
        if name is None:
            continue
        value, _ = f.get_field(name, (), fields)
        if isinstance(value, (Text, Picture)):
            if text:
                out.append(Piece(text))
                text = ""
            out += to_pieces(value, default_size)
            continue
        value = f.convert_field(value, conversion)
        if spec and "{" in spec:  # a nested field: {percent:{width}}
            spec = f.vformat(spec, (), fields)
        text += f.format_field(value, spec or "")
    if text:
        out.append(Piece(text))
    return out


def check_format(widget: str, option: str, fmt: object, **fields: Any) -> str:
    """A format option, checked by formatting it once with `fields`."""
    if not isinstance(fmt, str):
        raise ValueError(f"{widget}: {option} must be a string: {fmt!r}")
    try:
        fmt.format(*fields.values(), **fields)
    except (IndexError, KeyError, ValueError, AttributeError) as e:
        raise ValueError(f"{widget}: bad {option} {fmt!r}: {e}") from None
    return fmt
