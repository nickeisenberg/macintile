"""Popup styles: their options, layouts, drawing (on a recording canvas),
and the behaviour every drawn style shares (``Controller``)."""

from __future__ import annotations

from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any, cast

import pytest

from macintile import widget
from macintile.color import RGBA
from macintile.geometry import Rect
from macintile.popup import Item, Separator, Slider, Submenu
from macintile.popupstyle import (
    FlatStyle,
    GridStyle,
    NativeStyle,
    RetroStyle,
    State,
    TerminalStyle,
)
from macintile.popupstyle.base import Controller, Effect, place, place_beside
from macintile.widget.base import Context

CELL = (8.0, 16.0)


def measure(text: str, font: str | None, size: float) -> tuple[float, float]:
    """Every character a cell wide, like a monospaced font."""
    return len(text) * CELL[0], CELL[1]


class Recorder:
    """A Canvas that keeps what was drawn."""

    def __init__(self):
        self.calls: list[tuple[Any, ...]] = []

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: RGBA,
        font: str | None,
        size: float,
    ) -> None:
        self.calls.append(("text", x, y, s, color))

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        radius: float = 0,
    ) -> None:
        self.calls.append(("rect", x, y, w, h, color))

    def frame(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: RGBA,
        width: float = 1,
        radius: float = 0,
    ) -> None:
        self.calls.append(("frame", x, y, w, h, color))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: RGBA,
        width: float = 1,
    ) -> None:
        self.calls.append(("line", x1, y1, x2, y2, color))

    def polygon(
        self, points: Sequence[tuple[float, float]], color: RGBA
    ) -> None:
        self.calls.append(("polygon", tuple(points), color))

    def measure(
        self, s: str, font: str | None, size: float
    ) -> tuple[float, float]:
        return measure(s, font, size)

    def lines(self, style, layout):
        """The text drawn, as the grid's lines of characters."""
        cols = round(layout.w / CELL[0])
        rows = round(layout.h / CELL[1])
        grid = [[" "] * cols for _ in range(rows)]
        for call in self.calls:
            if call[0] == "text":
                _, x, y, s, _ = call
                grid[round(y / CELL[1])][round(x / CELL[0])] = s
        return ["".join(r).rstrip() for r in grid]


def menu(calls=None):
    calls = [] if calls is None else calls
    return [
        Item("Sound"),  # a heading
        Slider(0.5, lambda v: calls.append(("volume", v))),
        Separator(),
        Item("Mute", lambda: calls.append("mute"), checked=True),
        Item("Settings…", lambda: calls.append("settings")),
    ]


# -- options ------------------------------------------------------------------


def test_styles_check_their_options():
    with pytest.raises(ValueError, match="foreground"):
        TerminalStyle(foreground="green")
    with pytest.raises(ValueError, match="border_style"):
        TerminalStyle(border_style="wavy")
    with pytest.raises(ValueError, match="cursor"):
        TerminalStyle(cursor="beam")
    with pytest.raises(ValueError, match="bar"):
        TerminalStyle(bar="#")
    with pytest.raises(ValueError, match="theme"):
        RetroStyle(theme="amiga")
    with pytest.raises(ValueError, match="fontsize"):
        FlatStyle(fontsize=0)
    # cell counts are whole numbers
    with pytest.raises(ValueError, match="padding"):
        TerminalStyle(padding=1.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="slider_width"):
        TerminalStyle(slider_width=12.5)  # type: ignore[arg-type]


def test_replace_makes_a_checked_copy():
    base = TerminalStyle(border_style="double")
    amber = base.replace(foreground="#ffb000")
    assert amber.foreground == "#ffb000"
    assert amber.border_style == "double"
    assert base.foreground == "#33ff66"
    with pytest.raises(ValueError):
        base.replace(foreground="amber")


def test_a_widget_takes_a_popup_style():
    hacker = TerminalStyle()
    assert widget.Volume(popup=hacker).popup is hacker
    assert widget.Volume().popup is None  # the macOS menu
    with pytest.raises(ValueError, match="popup"):
        widget.Volume(popup="terminal")


def test_widget_defaults_can_give_every_widget_a_style():
    hacker = TerminalStyle()
    w, own = widget.Battery(), widget.Battery(popup=FlatStyle())
    w.configure({"popup": hacker})
    own.configure({"popup": hacker})
    assert w.popup is hacker
    assert isinstance(own.popup, FlatStyle)  # its own wins


def test_the_click_passes_the_widgets_style():
    class WM:
        def __init__(self):
            self.styles = []

        def show_popup(self, entries, style=None):
            self.styles.append(style)

        def open_settings(self, page=""):
            pass

    wm, style = WM(), FlatStyle()
    widget.ControlCenter(popup=style).click(
        cast(Context, SimpleNamespace(wm=wm)), None, 1
    )
    assert wm.styles == [style]


# -- the terminal style -------------------------------------------------------


def test_terminal_style_draws_a_box_with_its_entries():
    style = TerminalStyle(slider_width=4)
    entries = menu()
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State())
    assert canvas.lines(style, layout) == [
        "┌───────────────┐",
        "│   Sound       │",  # a heading, over the items' text
        "│   [██░░]  50% │",
        "├───────────────┤",
        "│ ✓ Mute        │",
        "│   Settings…   │",
        "└───────────────┘",
    ]


def test_terminal_style_shows_the_slider_live_value():
    style = TerminalStyle(slider_width=4, border_style="none", padding=0)
    entries = menu()
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State(values={1: 1.0}))
    assert (
        canvas.lines(style, layout)[1] == "  [████] 100%"
    )  # under the items' text


def test_border_styles_and_arrow_cursor():
    style = TerminalStyle(border_style="ascii", cursor="arrow", check="x")
    entries = [
        Item("On", lambda: None, checked=True),
        Item("Off", lambda: None),
    ]
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State(selected=1))
    assert canvas.lines(style, layout) == [
        "+---------+",
        "|   x On  |",
        "| >   Off |",
        "+---------+",
    ]


def test_block_cursor_fills_the_selected_line():
    style = TerminalStyle()
    entries = [Item("One", lambda: None), Item("Two", lambda: None)]
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State(selected=1))
    highlight = (0.2, 1.0, 0.4, 1.0)
    fills = [c for c in canvas.calls if c[0] == "rect" and c[5] == highlight]
    # the line inside the border: from the border's cell to the other's
    assert [c[1:5] for c in fills] == [(8.0, 32.0, 5 * 8.0, 16.0)]


def test_flat_style_has_no_border():
    style = FlatStyle(padding=0)
    entries = [
        Item("One", lambda: None),
        Separator(),
        Item("Two", lambda: None),
    ]
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State())
    assert canvas.lines(style, layout) == ["One", "───", "Two"]


def test_rows_cover_each_line_and_the_slider_track():
    style = TerminalStyle(slider_width=4)
    layout = style.layout(menu(), measure)
    assert [r.index for r in layout.rows] == [0, 1, 2, 3, 4]
    slider = layout.rows[1]
    # the line inside the border; the track inside the brackets
    assert slider.rect == Rect(8, 32, 15 * 8, 16)
    assert slider.track == Rect(5 * 8, 32, 4 * 8, 16)


# -- a grid style of one's own ------------------------------------------------


def test_a_new_grid_style_fills_in_a_few_methods():
    class Shout(GridStyle):
        def draw_item(self, grid, line, col, width, item, entries, selected):
            grid.text(line, col, item.title.upper(), (1, 1, 1, 1))

    style = Shout(padding=0)
    entries = [Item("quiet", lambda: None)]
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State())
    assert canvas.lines(style, layout) == ["QUIET"]


# -- the retro style ----------------------------------------------------------


@pytest.mark.parametrize("theme", ["mac", "win95"])
def test_retro_style_lays_out_and_draws(theme):
    style = RetroStyle(theme=theme)
    entries = menu()
    layout = style.layout(entries, measure)
    assert [r.index for r in layout.rows] == [0, 1, 2, 3, 4]
    tops = [r.rect.y for r in layout.rows]
    assert tops == sorted(tops)  # one under the other
    canvas = Recorder()
    style.draw(canvas, entries, layout, State(selected=3))
    drawn = [c[3] for c in canvas.calls if c[0] == "text"]
    assert drawn == ["Sound", "✓", "Mute", "Settings…"]


def test_retro_mac_has_a_hard_shadow_and_inverts_the_selection():
    style = RetroStyle(theme="mac")
    entries = [Item("Open", lambda: None)]
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State(selected=0))
    black, white = (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0)
    first = canvas.calls[0]
    assert first[0] == "rect" and first[1:3] == (2.0, 2.0)  # the shadow
    assert first[5] == black
    (text,) = [c for c in canvas.calls if c[0] == "text"]
    assert text[4] == white  # white on the black selection


def test_retro_colours_default_to_the_theme():
    assert RetroStyle(theme="win95").colour("highlight") == (
        0.0,
        0.0,
        128 / 255,
        1.0,
    )
    navy_off = RetroStyle(theme="win95", highlight="#800000")
    assert navy_off.colour("highlight") == (128 / 255, 0.0, 0.0, 1.0)


# -- behaviour: Controller ----------------------------------------------------


def run(effect: Effect) -> None:
    """Run what an effect asks to run (it must ask)."""
    assert effect.run is not None
    effect.run()


def controller(calls=None):
    style = TerminalStyle(slider_width=4)
    entries = menu(calls)
    return Controller(entries, style.layout(entries, measure))


def test_hover_selects_only_what_can_be_picked():
    c = controller()
    assert c.hover(20, 5 * 16 + 4).redraw  # "Settings…"
    assert c.state.selected == 4
    assert c.hover(20, 1 * 16 + 4).redraw  # the heading: nothing
    assert c.state.selected is None
    assert not c.hover(20, 1 * 16 + 8).redraw  # no change, no redraw


def test_clicking_an_item_closes_then_runs_it():
    calls = []
    c = controller(calls)
    effect = c.press(20, 4 * 16 + 4)  # "Mute"
    assert effect.close
    assert calls == []  # not yet: after the popup closes
    run(effect)
    assert calls == ["mute"]


def test_clicking_and_dragging_a_slider_sets_its_value():
    calls = []
    c = controller(calls)
    track = c.layout.rows[1].track
    assert track is not None
    effect = c.press(track.x + track.w / 4, track.y + 1)
    assert effect.redraw and not effect.close
    run(effect)
    assert calls == [("volume", 0.25)]
    run(c.drag(track.right + 50, 0))  # past the end: full
    assert calls[-1] == ("volume", 1.0)
    assert c.state.value(c.entries, 1) == 1.0
    c.release()
    assert c.drag(track.x, 0).run is None  # no longer dragging


def test_keys_move_pick_adjust_and_close():
    calls = []
    c = controller(calls)
    c.key("down")
    assert c.state.selected == 1  # the slider: the heading is skipped
    run(c.key("right"))
    assert calls == [("volume", 0.55)]
    c.key("down")
    c.key("down")
    assert c.state.selected == 4
    c.key("down")
    assert c.state.selected == 1  # round to the top
    c.key("up")
    assert c.state.selected == 4
    effect = c.key("return")
    assert effect.close
    run(effect)
    assert calls[-1] == "settings"
    assert c.key("escape").close


def test_place_puts_the_popup_under_the_widget_on_its_display():
    screen = Rect(0, 0, 1000, 800)
    widget_at = Rect(300, 0, 60, 26)
    assert place((200, 100), widget_at, (0, 0), screen) == (300, 26)
    # near the right edge: moved left to stay on the display
    assert place((200, 100), Rect(950, 0, 40, 26), (0, 0), screen) == (800, 26)
    # no widget: at the pointer
    assert place((200, 100), None, (500, 400), screen) == (500, 400)
    # on a bottom bar: over the widget
    assert place((200, 100), Rect(300, 774, 60, 26), (0, 0), screen) == (
        300,
        674,
    )


def test_native_style_is_the_default_and_takes_no_options():
    assert NativeStyle() == NativeStyle()
    with pytest.raises(TypeError):
        NativeStyle(foreground="#fff")  # type: ignore[call-arg]


# -- submenus -----------------------------------------------------------------


def sub_menu(calls=None):
    calls = [] if calls is None else calls
    recent = Submenu(
        "Recent Items",
        [
            Item("Applications"),
            Item("Terminal", lambda: calls.append("terminal")),
        ],
    )
    return [
        Item("About", lambda: calls.append("about")),
        recent,
        Item("Sleep", lambda: calls.append("sleep")),
    ]


def sub_controller(calls=None, child=False):
    style = TerminalStyle()
    entries = sub_menu(calls)
    return Controller(entries, style.layout(entries, measure), child=child)


def test_hovering_a_submenu_opens_it_after_a_moment():
    c = sub_controller()
    effect = c.hover(20, 2 * 16 + 4)  # "Recent Items"
    assert (effect.open, effect.delay) == (1, True)
    # onto another line: the open submenu closes
    assert c.hover(20, 3 * 16 + 4).close_child
    # off the menu with the submenu's line lit (into the submenu): stays
    c.hover(20, 2 * 16 + 4)
    effect = c.hover(500, 500)
    assert not effect.redraw and not effect.close_child
    assert c.state.selected == 1


def test_clicking_or_keys_open_a_submenu_at_once():
    c = sub_controller()
    effect = c.press(20, 2 * 16 + 4)
    assert (effect.open, effect.delay, effect.close) == (1, False, False)
    c.key("down")  # Sleep
    c.key("up")  # Recent Items
    assert c.key("right").open == 1
    assert c.key("return").open == 1


def test_in_a_submenu_left_and_escape_go_back():
    c = sub_controller(child=True)
    assert c.key("left").back
    effect = c.key("escape")
    assert effect.back and not effect.close
    # the top menu: Escape closes, left does nothing
    top = sub_controller()
    assert top.key("escape").close
    assert top.key("left") == Effect()


def test_a_submenu_opened_from_the_keyboard_starts_on_its_first_line():
    calls = []
    entries = sub_menu(calls)[1].entries
    c = Controller(entries, TerminalStyle().layout(entries, measure), True)
    c.select_first()
    assert c.state.selected == 1  # the heading is skipped
    run(c.key("return"))
    assert calls == ["terminal"]


def test_place_beside_lines_a_submenu_up_with_its_line():
    screen = Rect(0, 0, 1000, 800)
    parent = Rect(100, 30, 200, 300)
    row = Rect(108, 60, 184, 16)  # its line, on screen
    # right of the menu, its first line (16 down) level with the row
    assert place_beside((150, 100), parent, row, 16, screen) == (300, 44)
    # no room on the right: left of the menu
    far = Rect(800, 30, 150, 300)
    assert place_beside((150, 100), far, row, 16, screen) == (650, 44)


def test_place_beside_opens_a_submenu_up_when_it_doesnt_fit_below():
    screen = Rect(0, 0, 1000, 800)
    parent = Rect(100, 450, 200, 300)
    row = Rect(108, 700, 184, 16)  # its line, near the bottom
    # its last line (8 up from its bottom) level with the row
    assert place_beside((150, 200), parent, row, 8, screen, 8) == (300, 524)
    # too tall to open up either: kept on the screen
    assert place_beside((150, 790), parent, row, 8, screen, 8) == (300, 0)


def test_terminal_style_marks_a_submenu_line():
    style = TerminalStyle()
    entries = sub_menu()
    layout = style.layout(entries, measure)
    canvas = Recorder()
    style.draw(canvas, entries, layout, State())
    assert canvas.lines(style, layout)[1:4] == [
        "│ About          │",
        "│ Recent Items ▸ │",
        "│ Sleep          │",
    ]


def test_retro_style_marks_a_submenu_line():
    style = RetroStyle(theme="win95")
    entries = sub_menu()
    canvas = Recorder()
    style.draw(canvas, entries, style.layout(entries, measure), State())
    texts = [c[3] for c in canvas.calls if c[0] == "text"]
    assert texts == ["About", "Recent Items", "▶", "Sleep"]


# -- other apps' menus, and closing -------------------------------------------


def test_an_apps_menu_becomes_popup_entries(monkeypatch):
    from macintile.native import menubaritem

    pressed = []
    monkeypatch.setattr(menubaritem, "press", pressed.append)
    # "recent" opens a submenu the app fills in only when it opens
    monkeypatch.setattr(menubaritem, "has_submenu", lambda e: e == "recent")
    E = menubaritem.Entry
    help_entry = E("Help", True, False, "help", [])
    app_menu = [
        E("Signed in", False, False, "status", []),
        E("", False, False, None, []),
        E("Renew", True, True, "renew", []),
        E("More", True, False, "more", [help_entry]),
        E("Recent", True, False, "recent", []),
        E("Share", False, False, "share", [help_entry]),
    ]
    entries = menubaritem.popup_entries(app_menu)
    status, sep, renew, more, recent, share = entries
    # a submenu not read, and a disabled one: headings, nothing to press
    assert recent == Item("Recent")
    assert share == Item("Share")
    assert status == Item("Signed in")  # disabled: a heading
    assert isinstance(sep, Separator)
    assert isinstance(renew, Item) and renew.title == "Renew"
    assert renew.checked
    assert isinstance(more, Submenu) and more.title == "More"
    (help_,) = more.entries
    assert isinstance(help_, Item)
    for item in (renew, help_):
        assert item.action is not None
        item.action()
    assert pressed == ["renew", "help"]


def test_a_click_on_the_widget_that_just_closed_its_popup_does_nothing():
    from macintile.native.popuppanel import closing_click

    volume, battery = widget.Volume(), widget.Battery()
    # by the widget itself: it may have moved (its text grew) meanwhile
    assert closing_click(volume, volume, 10.0, now=10.1)
    assert not closing_click(volume, volume, 10.0, now=11.0)  # long ago
    assert not closing_click(battery, volume, 10.0, now=10.1)
    assert not closing_click(None, None, 10.0, now=10.1)  # not a click


def test_each_app_menu_title_owns_its_own_popup():
    from macintile.bar.manager import popup_owner
    from macintile.native.popuppanel import closing_click

    menus, volume = widget.AppMenu(), widget.Volume()
    file_ = popup_owner(menus, (1, 2, "File"))
    edit = popup_owner(menus, (1, 3, "Edit"))
    assert popup_owner(volume, None) is volume  # one popup per widget
    # File's menu just closed by the click on Edit: Edit's still opens
    assert not closing_click(edit, file_, 10.0, now=10.1)
    # a click on File itself only closes File's menu
    again = popup_owner(menus, (1, 2, "File"))
    assert closing_click(again, file_, 10.0, now=10.1)


# -- a popup taller than its display ------------------------------------------


def tall(n=30):
    style = TerminalStyle()
    entries = [Item(f"item {i}", lambda: None) for i in range(n)]
    layout = style.layout(entries, measure)  # 32 lines of 16 points
    return Controller(entries, layout, visible_h=160)


def test_a_tall_popup_scrolls_within_its_layout():
    c = tall()
    assert c.scroll_by(-50) == Effect()  # already at the top
    effect = c.scroll_by(100)
    assert effect.redraw and effect.close_child
    assert c.state.scroll == 100
    c.scroll_by(10_000)
    assert c.state.scroll == 32 * 16 - 160  # the bottom shows


def test_events_land_on_the_scrolled_lines():
    c = tall()
    c.scroll_by(5 * 16)
    c.hover(20, 4)  # the top line shown: line 5, item 4 (after the border)
    assert c.state.selected == 4


def test_the_keyboard_scrolls_to_the_selection():
    c = tall()
    for _ in range(12):
        c.key("down")
    assert c.state.selected == 11
    # item 11 is on line 12: its bottom (13 * 16) at the bottom shown
    assert c.state.scroll == 13 * 16 - 160
    c.key("up")
    for _ in range(11):
        c.key("up")
    assert c.state.selected == 29  # round to the last
    assert c.state.scroll == 32 * 16 - 160
    c.key("down")
    assert (c.state.selected, c.state.scroll) == (0, 0)


def test_wide_characters_take_two_cells():
    from macintile.popupstyle.grid import cells

    assert cells("cafe") == 4
    assert cells("咖啡") == 4
    assert cells("☕") == 2
    assert cells("e\u0301") == 1  # e and a combining accent
    style = TerminalStyle(padding=0, border_style="none")
    entries = [Item("咖啡店", lambda: None), Item("abc", lambda: None)]
    layout = style.layout(entries, measure)
    assert layout.w == 6 * CELL[0]  # sized for the wide title
    canvas = Recorder()
    style.draw(canvas, entries, layout, State())
    xs = [c[1] for c in canvas.calls if c[0] == "text"][:3]
    assert xs == [0, 2 * CELL[0], 4 * CELL[0]]


def test_back_from_a_submenu_then_hovering_its_line_reopens_it():
    c = sub_controller()
    c.hover(20, 2 * 16 + 4)  # "Recent Items": it opens
    c.child_open = True
    assert c.hover(20, 2 * 16 + 8) == Effect()  # open: nothing to do
    c.child_open = False  # back with ← or Escape
    effect = c.hover(20, 2 * 16 + 8)
    assert (effect.open, effect.delay) == (1, True)
