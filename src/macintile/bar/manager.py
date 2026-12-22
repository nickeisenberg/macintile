"""The bars at runtime.

One window per display that has a bar in the config's `screens`, redrawn when
macintile's state changes and on the widgets' timers, and the clicks on them.

Where each bar goes is worked out with the screens (`wm`), since a bar
takes room the screen's windows then leave free (`Screen.bars`).
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Sequence
from typing import Any

from macintile.bar.config import Bar
from macintile.bar.layout import BarGeometry, Block, Layout, hit, layout
from macintile.canvas import Op
from macintile.decoration import Area, Slot, clips, draw_all
from macintile.geometry import Rect
from macintile.native import (
    battery,
    displays,
    menubaritem,
    runloop,
    volume,
    vpn,
    wifi,
)
from macintile.native.bar import (
    BarWindow,
    Fill,
    Image,
    Shape,
    Text,
    measure,
)
from macintile.widget import appmenu as appmenu_widget
from macintile.widget import battery as battery_widget
from macintile.widget import volume as volume_widget
from macintile.widget import vpn as vpn_widget
from macintile.widget import wlan
from macintile.widget.base import Context, Widget
from macintile.widget.sep import Sep

log = logging.getLogger(__name__)

wlan.use_backend(wifi)
appmenu_widget.use_backend(menubaritem)
battery_widget.use_backend(battery)
volume_widget.use_backend(volume)
vpn_widget.use_backend(vpn)

TICK = 0.5  # seconds: how often the widgets' timers are checked
MIN_INTERVAL = 0.5  # the shortest update_interval honoured


def _measure(text: str, w: Widget, bold: bool = False) -> float:
    return measure(text, w.font, w.fontsize, bold)


class _Drawn:
    """One display's bar: its window and what it shows."""

    def __init__(self, bar: Bar, window: BarWindow) -> None:
        self.bar = bar
        self.window = window
        self.layout = Layout([], [])


class BarManager:
    """The bars of every screen: their windows, the widgets' polling, clicks.

    Keeps one window per configured bar, redraws them when the state changes,
    and moves them when the displays or the menu bar change.
    """

    def __init__(self, wm: Any) -> None:
        self.wm = wm
        self.hidden = False  # toggle(): off screen, the menu bar let through
        # by (screen index, position)
        self._drawn: dict[tuple[int, str], _Drawn] = {}
        self._scheduled = False
        self._generation = 0  # a new config stops the old timers
        self._last_poll: dict[int, float] = {}  # by id(widget)

    # -- set up -------------------------------------------------------------

    def bars_for(self, index: int) -> dict[str, Bar]:
        """The configured bars of the display at `index`, by position."""
        screens = self.wm.config.screens
        return screens[index].bars if index < len(screens) else {}

    def sync(self) -> None:
        """Match the windows to the screens and the config.

        One per bar of each screen. Call after the screens or the config
        change. A widget or bar that fails is logged, not raised: the caller
        has the windows to see to.
        """
        screens = self.wm.screens
        for key in list(self._drawn):
            index, position = key
            bar = self.bars_for(index).get(position)
            screen = screens[index] if index < len(screens) else None
            drawn = self._drawn[key]
            if bar is None or screen is None or drawn.bar is not bar:
                drawn.window.close()
                del self._drawn[key]
        for screen in screens:
            for position, bar in self.bars_for(screen.index).items():
                geo = screen.bars.get(position)
                if geo is None:
                    continue
                key = (screen.index, position)
                if key not in self._drawn:
                    window = BarWindow(self._click_handler(key))
                    self._drawn[key] = _Drawn(bar, window)
                window = self._drawn[key].window
                window.set_hidden(self.hidden)
                window.show(geo.rect)
        self._generation += 1
        self._last_poll.clear()
        self._start_ticking()
        self._poll_all(force=True)
        self.redraw()

    def toggle(self) -> None:
        """Hide the bars, or show them again.

        Hidden, the system menu bar can be reached where they were; windows
        stay where they are.
        """
        self.hidden = not self.hidden
        for drawn in self._drawn.values():
            drawn.window.set_hidden(self.hidden)

    def stop(self) -> None:
        """Stop polling and close the bars' windows."""
        self._generation += 1
        for drawn in self._drawn.values():
            drawn.window.close()
        self._drawn.clear()

    def contains(self, x: float, y: float) -> bool:
        """Whether a bar is at the point (Accessibility coordinates)."""
        return not self.hidden and any(
            (s.index, position) in self._drawn
            and geo.rect.contains_point(x, y)
            for s in self.wm.screens
            for position, geo in s.bars.items()
        )

    # -- drawing ------------------------------------------------------------

    def schedule_redraw(self) -> None:
        """Redraw once the current event is handled."""
        if self._drawn and not self._scheduled:
            self._scheduled = True
            runloop.call_soon(self._run_redraw)

    def _run_redraw(self) -> None:
        self._scheduled = False
        self.redraw()

    def _context(self, screen: Any) -> Context:
        wm = self.wm
        return Context(
            wm=wm,
            screen=screen,
            screens=wm.screens,
            groups=wm.groups,
            focused_screen=wm.current_screen,
        )

    def redraw(self) -> None:
        """Draw every bar.

        One that fails (logged) keeps what it showed, and the others are still
        drawn.
        """
        for screen in self.wm.screens:
            for position, geo in screen.bars.items():
                drawn = self._drawn.get((screen.index, position))
                if drawn is None:
                    continue
                try:
                    self._redraw(screen, geo, drawn)
                except Exception:
                    log.exception(
                        "drawing the %s bar of screen %d failed",
                        position,
                        screen.index,
                    )

    def _redraw(self, screen: Any, geo: BarGeometry, drawn: _Drawn) -> None:
        ctx = self._context(screen)
        blocks = [
            Block(i, w, w.safe_pieces(ctx))
            for i, w in enumerate(drawn.bar.widgets)
        ]
        bar = drawn.bar
        height = geo.height
        drawn.layout = layout(
            blocks, _inner(geo.spans, bar.radius, height), _measure, height
        )
        widgets = bar.widgets
        areas = _clips(widgets, drawn.layout, height, geo.inset)
        fills, texts, pictures = _drawing(widgets, drawn.layout, areas)
        under, over = _decorations(
            widgets, drawn.layout, height, bar.background, geo.inset
        )
        shape = None
        if bar.shaped:
            shape = Shape(
                geo.spans,
                geo.inset,
                bar.radius,
                bar.border,
                bar.border_width,
            )
        drawn.window.draw(
            bar.background, fills, texts, under, over, shape, pictures
        )

    # -- timers -------------------------------------------------------------

    def _widgets(self) -> list[Widget]:
        seen: dict[int, Widget] = {}
        for drawn in self._drawn.values():
            for w in drawn.bar.widgets:
                seen[id(w)] = w
        return list(seen.values())

    def _poll_all(self, force: bool = False) -> bool:
        """Poll the widgets whose time has come. True if any was."""
        now = time.monotonic()
        polled = False
        for w in self._widgets():
            interval = w.update_interval
            if interval is None:
                continue
            last = self._last_poll.get(id(w))
            try:
                # half a tick early, so a 1s clock ticks every second
                wait = max(MIN_INTERVAL, interval) - TICK / 2
            except TypeError:
                if force:  # once per config, not every tick
                    log.error(
                        "%r: update_interval must be a number, not %r: "
                        "polled only once",
                        w,
                        interval,
                    )
                wait = math.inf
            due = last is None or now - last >= wait
            if force or due:
                self._last_poll[id(w)] = now
                polled = True
                try:
                    w.poll()
                except Exception:
                    log.exception("%r: poll failed", w)
        return polled

    def _start_ticking(self) -> None:
        """Start the timer, for this config and these screens.

        `sync` and `stop` move on `_generation`, which ends the old one.
        """
        if self._drawn:
            runloop.call_later(TICK, self._tick, self._generation)

    def _tick(self, generation: int) -> None:
        if generation != self._generation:
            return
        try:
            self._check_menu_bar()
            polled = self._poll_all()
            finished = [w for w in self._widgets() if w.changed]
            for w in finished:
                w.changed = False
            if polled or finished:
                self.redraw()
        except Exception:
            log.exception("bar timer failed")
        runloop.call_later(TICK, self._tick, generation)

    def _check_menu_bar(self) -> None:
        """Move the bars when the menu bar hides or shows.

        That moves the bars, and the room the windows get, and macOS sends no
        event for it.
        """
        hidden = displays.menu_bar_hidden()
        if hidden != self.wm.menu_bar_hidden:
            log.info("the menu bar now %s", "hides" if hidden else "shows")
            self.wm.screens_changed()

    # -- clicks -------------------------------------------------------------

    def _click_handler(self, key: tuple[int, str]) -> Any:
        def on_click(x: float, button: int) -> None:
            self._click(key, x, button)

        return on_click

    def _click(self, key: tuple[int, str], x: float, button: int) -> None:
        index, position = key
        drawn = self._drawn.get(key)
        if drawn is None or index >= len(self.wm.screens):
            return
        found = hit(drawn.layout, x)
        if found is None:
            return
        slot, key = found
        widget = drawn.bar.widgets[slot]
        log.debug("bar click: %r key=%r button %d", widget, key, button)
        screen = self.wm.screens[index]
        ctx = self._context(screen)
        box = next(b for b in drawn.layout.boxes if b.slot == slot)
        x0, w0 = box.x, box.w
        if widget.anchor_piece:
            piece = next(
                (
                    p
                    for p in drawn.layout.placed
                    if p.slot == slot and p.x <= x < p.x + p.w
                ),
                None,
            )
            if piece is not None:
                x0, w0 = piece.x, piece.w
        geo = screen.bars.get(position)
        if geo is not None:
            r = geo.rect
            # on the drawn bar, not its margin: popups open below it (above
            # a bottom bar)
            top = r.y + geo.inset
            ctx.anchor = Rect(r.x + x0, top, w0, geo.height)
        # a command the click runs (lazy.open_menu_bar_item) opens there,
        # in the widget's popup style
        self.wm.click_anchor = ctx.anchor
        self.wm.click_widget = widget
        self.wm.click_owner = popup_owner(widget, key)
        try:
            widget.click(ctx, key, button)
        finally:
            self.wm.click_anchor = None
            self.wm.click_widget = None
            self.wm.click_owner = None
        self.wm.after_command()


def popup_owner(widget: Widget, key: Any) -> object:
    """Whose popup a click on `widget` (its piece `key`) opens.

    The widget; one whose pieces open menus of their own (AppMenu's titles)
    owns one per piece, so a click on another piece opens that menu rather than
    only closing the open one.
    """
    return (widget, key) if widget.anchor_piece else widget


def _inner(
    spans: Sequence[tuple[float, float]], radius: float, height: float
) -> list[tuple[float, float]]:
    """The spans the widgets get.

    In from a rounded bar's ends by half its radius as drawn (at most half its
    `height`), clear of the curve.
    """
    pad = min(radius, height / 2) / 2
    return [(a + pad, max(a + pad, b - pad)) for a, b in spans]


def _slots(
    widgets: Sequence[Widget], lay: Layout
) -> tuple[list[int], list[Slot]]:
    """The widgets that show something, for the decorations.

    Their indexes and their slots: those with text placed, not a Spacer or an
    empty WindowName.
    """
    shown = {p.slot for p in lay.placed}
    boxes = [box for box in lay.boxes if box.slot in shown]
    slots = [
        Slot(
            box.x,
            box.w,
            box.left,
            box.right,
            widgets[box.slot].decorations,
            widgets[box.slot].background,
        )
        for box in boxes
    ]
    return [box.slot for box in boxes], slots


def _decorations(
    widgets: Sequence[Widget],
    lay: Layout,
    height: float,
    background: Any,
    top: float = 0.0,
) -> tuple[list[Op], list[Op]]:
    """The widgets' decorations, as recorded drawing.

    Under the widgets' backgrounds, and over them. Only widgets that show
    something have them.
    """
    _, slots = _slots(widgets, lay)
    if not any(s.decorations for s in slots):
        return [], []
    try:
        return draw_all(slots, height, background, top)
    except Exception:
        log.exception("drawing the bar's decorations failed")
        return [], []


def _clips(
    widgets: Sequence[Widget], lay: Layout, height: float, top: float = 0.0
) -> dict[int, tuple[Area, ...]]:
    """By widget index, the areas its backgrounds are kept to.

    Inside its pills and borders (`Decoration.area`); a widget not here has
    none.
    """
    indexes, slots = _slots(widgets, lay)
    if not any(s.decorations for s in slots):
        return {}
    try:
        found = clips(slots, height, top)
    except Exception:
        log.exception("working out the decorations' areas failed")
        return {}
    return {i: a for i, a in zip(indexes, found, strict=True) if a}


def _drawing(
    widgets: Sequence[Widget],
    lay: Layout,
    areas: dict[int, tuple[Area, ...]] | None = None,
) -> tuple[list[Fill], list[Text], list[Image]]:
    """What to draw for a laid out bar.

    Widget and piece backgrounds (kept to the widget's `areas`, from `_clips`),
    then the text and the pictures.
    """
    areas = areas or {}
    fills: list[Fill] = []
    texts: list[Text] = []
    pictures: list[Image] = []
    for box in lay.boxes:
        bg = widgets[box.slot].background
        w = box.w - box.left - box.right  # not its decorations' room
        if bg is not None and w > 0:
            fills.append(
                Fill(box.x + box.left, w, bg, 1.0, areas.get(box.slot, ()))
            )
    for p in lay.placed:
        w = widgets[p.slot]
        if isinstance(w, Sep):
            if w.linewidth > 0:
                x = p.x + p.w / 2 - w.linewidth / 2
                fills.append(
                    Fill(
                        x,
                        w.linewidth,
                        w.foreground,
                        w.size_percent / 100,
                        areas.get(p.slot, ()),
                    )
                )
            continue
        if p.piece.background is not None:
            fills.append(
                Fill(p.x, p.w, p.piece.background, 1.0, areas.get(p.slot, ()))
            )
        if p.piece.image is not None:
            pictures.append(Image(p.x + p.piece.pad, p.piece.image))
            continue
        texts.append(
            Text(
                p.x + p.piece.pad,
                p.text,
                p.piece.color or w.foreground,
                w.font,
                w.fontsize,
                p.piece.bold,
            )
        )
    return fills, texts, pictures
