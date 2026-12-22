"""The bar's pure parts: where it goes, how its widgets are laid out, what
each widget shows, and the config."""

import itertools
import os
import threading
import time
from types import SimpleNamespace
from typing import Any, cast

import pytest

from macintile import confreader, widget
from macintile.bar.config import Bar
from macintile.bar.layout import (
    Block,
    Notch,
    bar_geometry,
    hit,
    layout,
    reserve,
    split_for_notch,
    truncate,
)
from macintile.bar.manager import _drawing, _inner
from macintile.config import Group as GroupSpec
from macintile.config import Screen as ScreenSpec
from macintile.confreader import ConfigError
from macintile.decoration import Decoration
from macintile.geometry import Rect
from macintile.group import Group
from macintile.layout import Columns, MonadTall
from macintile.native.bar import Fill
from macintile.native.wifi import WifiStatus
from macintile.popupstyle import TerminalStyle
from macintile.screen import Screen
from macintile.widget.base import Context, Icon, Picture, Piece, Text

WHITE = (1.0, 1.0, 1.0, 1.0)
NO_CTX = cast(Context, None)  # widgets that ignore it

# -- where the bar goes ------------------------------------------------------

LAPTOP = Rect(0, 0, 1500, 1000)
NOTCH = Notch(left=650, right=850, height=30)


def test_hidden_menu_bar_beside_a_notch_fills_the_strip():
    usable = Rect(0, 30, 1500, 970)  # macOS leaves the notch strip out
    geo = bar_geometry(LAPTOP, usable, 24, True, NOTCH)
    assert geo.rect == Rect(0, 0, 1500, 30)  # the notch's height, not 24
    assert geo.spans == ((0, 650), (850, 1500))
    assert reserve(usable, geo.rect) == usable  # no room lost


def test_hidden_menu_bar_without_a_notch_takes_the_top():
    frame = Rect(100, -1080, 1920, 1080)
    geo = bar_geometry(frame, frame, 24, True, None)
    assert geo.rect == Rect(100, -1080, 1920, 24)
    assert geo.spans == ((0, 1920),)
    assert reserve(frame, geo.rect) == Rect(100, -1056, 1920, 1056)


def test_bottom_bar_sits_above_the_dock():
    usable = Rect(0, 30, 1500, 900)  # menu bar above, Dock below
    geo = bar_geometry(LAPTOP, usable, 24, True, NOTCH, 31, position="bottom")
    assert geo.rect == Rect(0, 906, 1500, 24)  # no notch, no menu bar
    assert geo.spans == ((0, 1500),) and geo.inset == 0
    assert reserve(usable, geo.rect, "bottom") == Rect(0, 30, 1500, 876)


def test_floating_bottom_bar():
    usable = Rect(80, 0, 1420, 1000)  # a Dock on the left
    geo = bar_geometry(
        LAPTOP, usable, 24, False, None, margin=6, position="bottom"
    )
    assert geo.rect == Rect(80, 964, 1420, 36)
    assert geo.spans == ((6, 1414),) and geo.inset == 6 and geo.height == 24
    # windows stop above it and its margin
    assert reserve(usable, geo.rect, "bottom").bottom == 964


def test_top_and_bottom_bars_both_take_room():
    frame = Rect(0, 0, 1920, 1080)
    top = bar_geometry(frame, frame, 24, True, None)
    bottom = bar_geometry(frame, frame, 30, True, None, position="bottom")
    rect = reserve(reserve(frame, top.rect), bottom.rect, "bottom")
    assert rect == Rect(0, 24, 1920, 1026)


def test_hidden_menu_bar_never_shows_below_the_bar():
    frame = Rect(100, -1080, 1920, 1080)
    assert bar_geometry(frame, frame, 24, True, None, 28).rect.h == 28
    assert bar_geometry(frame, frame, 32, True, None, 28).rect.h == 32
    usable = Rect(0, 30, 1500, 970)
    geo = bar_geometry(LAPTOP, usable, 24, True, NOTCH, 31)
    assert geo.rect == Rect(0, 0, 1500, 31)
    assert reserve(usable, geo.rect) == Rect(0, 31, 1500, 969)


def test_shown_menu_bar_puts_the_bar_below_it():
    usable = Rect(0, 30, 1500, 970)
    geo = bar_geometry(LAPTOP, usable, 24, False, NOTCH)
    assert geo.rect == Rect(0, 30, 1500, 24)  # no split: under the notch
    assert geo.spans == ((0, 1500),)
    assert reserve(usable, geo.rect) == Rect(0, 54, 1500, 946)


def test_a_floating_bar_keeps_its_margin_from_the_edges():
    frame = Rect(100, -1080, 1920, 1080)
    geo = bar_geometry(frame, frame, 24, True, None, 0, margin=6)
    assert geo.rect == Rect(100, -1080, 1920, 36)  # the bar and its margin
    assert geo.spans == ((6, 1914),)
    assert (geo.inset, geo.height) == (6, 24)
    assert reserve(frame, geo.rect).y == -1044  # windows start below it


def test_a_floating_bar_beside_a_notch_is_two_thinner_pieces():
    usable = Rect(0, 30, 1500, 970)
    geo = bar_geometry(LAPTOP, usable, 24, True, NOTCH, margin=4)
    assert geo.rect == Rect(0, 0, 1500, 30)  # the strip stays
    assert geo.spans == ((4, 646), (854, 1496))
    assert (geo.inset, geo.height) == (4, 22)


def test_a_floating_bar_under_a_shown_menu_bar():
    usable = Rect(0, 30, 1500, 970)
    geo = bar_geometry(LAPTOP, usable, 24, False, NOTCH, margin=5)
    assert geo.rect == Rect(0, 30, 1500, 34)
    assert geo.spans == ((5, 1495),)


def test_bar_shape_options_are_checked():
    assert not Bar([], 24).shaped
    assert Bar([], 24, margin=4, radius=8).shaped
    assert Bar([], 24, border="#ffffff", border_width=1).border == WHITE
    bads: list[dict[str, Any]] = [
        {"margin": -1},
        {"radius": "8"},
        {"border": "white"},
        {"border_width": -2},
    ]
    for bad in bads:
        with pytest.raises(ValueError, match="Bar"):
            Bar([], 24, **bad)


def test_a_floating_bar_stays_its_size_under_a_tall_menu_bar():
    frame = Rect(0, 0, 1920, 1080)
    geo = bar_geometry(frame, frame, 16, True, None, 24, margin=2)
    assert geo.rect.h == 24
    assert (geo.inset, geo.height) == (4, 16)  # centred, not stretched
    plain = bar_geometry(frame, frame, 16, True, None, 24)
    assert (plain.inset, plain.height) == (0, 24)  # as before


def test_a_margin_too_big_is_cut_to_fit(caplog):
    usable = Rect(0, 30, 1500, 970)
    narrow = Notch(left=40, right=1460, height=30)
    geo = bar_geometry(LAPTOP, usable, 24, True, narrow, margin=25)
    assert all(a < b for a, b in geo.spans)
    assert geo.spans[0] == (10, 30)
    assert "too big" in caplog.text


def test_a_border_alone_is_a_one_point_outline():
    b = Bar([], 24, border="#ffffff")
    assert (b.border_width, b.shaped) == (1, True)
    assert Bar([], 24).border_width == 0


def test_numbers_must_be_finite():
    for bad in (float("nan"), float("inf")):
        with pytest.raises(ValueError, match="margin"):
            Bar([], 24, margin=bad)


def test_widgets_keep_clear_of_a_rounded_bars_ends():
    assert _inner([(6, 100)], 0, 24) == [(6, 100)]
    assert _inner([(6, 100), (120, 200)], 10, 24) == [(11, 95), (125, 195)]
    assert _inner([(0, 4)], 10, 24) == [(5, 5)]  # empty, not inverted
    assert _inner([(0, 200)], 100, 24) == [(6, 194)]  # the curve: 12pt


# -- laying out widgets ------------------------------------------------------


def measure(text, w=None):
    return 10.0 * len(text)  # every character 10pt wide


def blocks(*widgets, pieces=None):
    pieces = pieces or {}
    return [
        Block(i, w, pieces.get(i, [Piece(t)] if (t := _text(w)) else []))
        for i, w in enumerate(widgets)
    ]


def _text(w):
    return getattr(w, "text", "")


def test_truncate():
    assert truncate("hello", 50, measure) == "hello"
    assert truncate("hello world", 60, measure) == "hello…"
    assert truncate("hello", 10, measure) == "…"
    assert truncate("hello", 5, measure) == ""


def test_spacer_pushes_the_rest_right():
    a = widget.TextBox("ab", padding=0)
    b = widget.TextBox("cd", padding=0)
    lay = layout(blocks(a, widget.Spacer(), b), [(0, 200)], measure)
    xs = {p.text: p.x for p in lay.placed}
    assert xs == {"ab": 0, "cd": 180}


def test_stretching_window_name_is_cut_to_fit():
    name = widget.WindowName(padding=0)
    clock = widget.TextBox("12:00", padding=0)
    bl = blocks(name, clock, pieces={0: [Piece("a very long title")]})
    lay = layout(bl, [(0, 120)], measure)
    texts = [p.text for p in lay.placed]
    assert texts == ["a very…", "12:00"]
    assert lay.placed[1].x == 70  # the clock keeps its room at the end


def test_notch_splits_at_the_first_spacer():
    left = widget.TextBox("L", padding=0)
    right = widget.TextBox("R", padding=0)
    bl = blocks(left, widget.Spacer(), right)
    assert [len(g) for g in split_for_notch(bl, 2)] == [1, 1]
    lay = layout(bl, [(0, 100), (150, 300)], measure)
    xs = {p.text: p.x for p in lay.placed}
    assert xs == {"L": 0, "R": 290}  # right of the notch, at its end


def test_no_spacer_puts_everything_left_of_the_notch():
    bl = blocks(widget.TextBox("A"), widget.TextBox("B"))
    assert [len(g) for g in split_for_notch(bl, 2)] == [2, 0]


def test_what_does_not_fit_is_left_out():
    bl = blocks(widget.TextBox("abcd", padding=0), widget.TextBox("ef"))
    lay = layout(bl, [(0, 30)], measure)
    assert [p.text for p in lay.placed] == ["ab…"]
    assert len(lay.boxes) == 1


def test_hit_finds_the_piece_and_its_key():
    gb = widget.GroupBox(padding=0, spacing=0)
    bl = [Block(0, gb, [Piece("1", key="1"), Piece("2", key="2")])]
    lay = layout(bl, [(0, 100)], measure)
    assert hit(lay, 5) == (0, "1")
    assert hit(lay, 15) == (0, "2")
    assert hit(lay, 50) is None


def test_drawing_fills_piece_backgrounds_under_the_text():
    gb = widget.GroupBox(padding=0)
    red = (1.0, 0.0, 0.0, 1.0)
    bl = [Block(0, gb, [Piece("1", WHITE, red, "1", pad=4)])]
    fills, texts, _ = _drawing([gb], layout(bl, [(0, 100)], measure))
    assert [(f.x, f.w, f.color) for f in fills] == [(0, 18, red)]
    assert [(t.x, t.text) for t in texts] == [(4, "1")]


def test_an_image_takes_its_size_and_is_drawn_not_written():
    img = widget.Image(app="Safari", size=20, padding=3)
    clock = widget.TextBox("12", padding=0)
    bl = [Block(0, img, img.pieces(NO_CTX)), Block(1, clock, [Piece("12")])]
    lay = layout(bl, [(0, 100)], measure)
    assert [(p.x, p.w) for p in lay.placed] == [(3, 20), (26, 20)]
    assert hit(lay, 10) == (0, None)
    _, texts, pictures = _drawing([img, clock], lay)
    assert [t.text for t in texts] == ["12"]
    assert [(i.x, i.icon) for i in pictures] == [
        (3, Icon("app", "Safari", 20.0))
    ]


def test_an_image_that_does_not_fit_is_left_out_not_cut():
    img = widget.Image("~/x.png", size=20, padding=0)
    lay = layout([Block(0, img, img.pieces(NO_CTX))], [(0, 15)], measure)
    assert lay.placed == []


def test_image_options():
    a = widget.Image("~/pics/start.png")
    assert a.value.endswith("/pics/start.png") and "~" not in a.value
    a.configure({"fontsize": 16})
    assert a.icon() == Icon("file", a.value, 20.0)  # fontsize * 1.25
    s = widget.Image(symbol="wifi", size=14, foreground="#ff0000")
    assert s.icon() == Icon("symbol", "wifi", 14.0, (1.0, 0.0, 0.0, 1.0))
    with pytest.raises(ValueError, match="one of"):
        widget.Image()
    with pytest.raises(ValueError, match="one of"):
        widget.Image("a.png", app="Safari")
    with pytest.raises(ValueError, match="size"):
        widget.Image(app="Safari", size=0)
    with pytest.raises(ValueError, match="non-empty"):
        widget.Image(symbol="")


def test_sep_is_a_centred_line():
    sep = widget.Sep(
        linewidth=2, size_percent=60, padding=5, foreground="#fff"
    )
    bl = [Block(0, sep, sep.pieces(NO_CTX))]
    lay = layout(bl, [(0, 100)], measure)
    assert [(b.x, b.w) for b in lay.boxes] == [(0, 12)]  # 5 + 2 + 5
    fills, texts, _ = _drawing([sep], lay)
    assert fills == [Fill(5, 2, WHITE, 0.6)] and texts == []
    with pytest.raises(ValueError):
        widget.Sep(size_percent=150)


# -- widgets -----------------------------------------------------------------


class Win:
    def __init__(self, name, app="App"):
        self.name, self.app = name, app


class FakeWM:
    def __init__(self):
        self.shown = []

    def show_group(self, group, screen=None):
        self.shown.append((group.name, screen.index if screen else None))


def two_screens():
    """Groups 1, 2 pinned to screen 0, 3 to screen 1, 4 to none."""
    wm = FakeWM()
    specs = [
        GroupSpec("1", screen_affinity=0),
        GroupSpec("2", screen_affinity=0),
        GroupSpec("3", screen_affinity=1),
        GroupSpec("4"),
    ]
    groups = [Group(None, s, [Columns(), MonadTall()]) for s in specs]
    screens = [Screen(None, i, LAPTOP, LAPTOP) for i in range(2)]
    screens[0].group, groups[0].screen = groups[0], screens[0]
    screens[1].group, groups[2].screen = groups[2], screens[1]
    return wm, screens, groups


def ctx(wm, screens, groups, screen=0, focused=0):
    return Context(wm, screens[screen], screens, groups, screens[focused])


def test_groupbox_shows_the_screens_own_groups():
    wm, screens, groups = two_screens()
    groups[1].windows = [Win("x")]
    gb = widget.GroupBox(
        active="#ffffff",
        inactive="#000000",
        this_current_screen_border="#ff0000",
        this_screen_border="#00ff00",
        highlight_method="block",
    )
    pieces = gb.pieces(ctx(wm, screens, groups))
    assert [p.text for p in pieces] == ["1", "2", "4"]
    one, two, four = pieces
    assert one.background == (1.0, 0.0, 0.0, 1.0)  # shown, focused screen
    assert one.color == (0.0, 0.0, 0.0, 1.0)  # empty
    assert two.background is None and two.color == WHITE  # has windows
    assert four.background is None  # unpinned: on the main display's bar
    other = gb.pieces(ctx(wm, screens, groups, screen=1))
    assert [p.text for p in other] == ["3"]
    assert other[0].background == (0.0, 1.0, 0.0, 1.0)  # not focused


def test_groupbox_text_highlight_and_hide_unused():
    wm, screens, groups = two_screens()
    gb = widget.GroupBox(
        highlight_method="text",
        this_current_screen_border="#ff0000",
        hide_unused=True,
    )
    pieces = gb.pieces(ctx(wm, screens, groups))
    assert [p.text for p in pieces] == ["1"]
    assert pieces[0].color == (1.0, 0.0, 0.0, 1.0)


def test_groupbox_visible_groups():
    wm, screens, groups = two_screens()
    gb = widget.GroupBox(visible_groups=["3", "1"])
    texts = [p.text for p in gb.pieces(ctx(wm, screens, groups))]
    assert texts == ["3", "1"]


def test_groupbox_click_shows_the_group_on_its_screen():
    wm, screens, groups = two_screens()
    gb = widget.GroupBox()
    c = ctx(wm, screens, groups, screen=1)
    gb.click(c, "2", 1)  # pinned to screen 0
    gb.click(c, "4", 1)  # unpinned: this bar's screen
    gb.click(c, "4", 3)  # right click: nothing
    assert wm.shown == [("2", 0), ("4", 1)]


def test_mouse_callbacks_run_instead():
    wm, screens, groups = two_screens()
    ran = []
    gb = widget.GroupBox(mouse_callbacks={"Button1": ran.append})
    gb.click(ctx(wm, screens, groups), "2", 1)
    assert ran == [wm] and wm.shown == []
    with pytest.raises(ValueError):
        widget.TextBox("x", mouse_callbacks={"Left": print})


def test_current_layout_and_its_click():
    wm, screens, groups = two_screens()
    cl = widget.CurrentLayout(fmt="[{}]")
    c = ctx(wm, screens, groups)
    assert cl.pieces(c) == [Piece("[columns]")]
    cl.click(c, None, 1)
    assert cl.pieces(c) == [Piece("[monadtall]")]


def test_window_name():
    wm, screens, groups = two_screens()
    win = Win("README.md", app="Editor")
    groups[0].windows = [win]
    groups[0].focus_history = [win]
    groups[0].floating = {win}
    wn = widget.WindowName(fmt="{app}: {name}", empty_text="-")
    assert wn.pieces(ctx(wm, screens, groups)) == [Piece("Editor: README.md")]
    assert wn.pieces(ctx(wm, screens, groups, screen=1)) == [Piece("-")]
    cur = widget.WindowName(for_current_screen=True)
    assert cur.pieces(ctx(wm, screens, groups, screen=1)) == [
        Piece("README.md")
    ]


def test_clock():
    wm, screens, groups = two_screens()
    c = ctx(wm, screens, groups)
    assert widget.Clock(format="x%%").pieces(c) == [Piece("x%")]


def wait_for(g):
    """Poll a GenPollText and wait for its thread."""
    g.poll()
    for _ in range(200):
        if g.changed:
            g.changed = False
            return
        time.sleep(0.01)
    raise AssertionError("the poll never finished")


RED = (1.0, 0.0, 0.0, 1.0)


def test_genpolltext_shows_strings_and_text():
    results = iter(
        [
            "one",
            Text("up", color="#f00"),
            ["a", Text("b", background="#f00")],
            None,
        ]
    )
    g = widget.GenPollText(lambda: next(results))
    assert g.pieces(NO_CTX) == []
    wait_for(g)
    assert g.pieces(NO_CTX) == [Piece("one")]
    wait_for(g)
    assert g.pieces(NO_CTX) == [Piece("up", RED)]
    wait_for(g)
    assert g.pieces(NO_CTX) == [Piece("a"), Piece("b", None, RED)]
    wait_for(g)
    assert g.pieces(NO_CTX) == []


def test_genpolltext_errors_show_a_mark():
    g = widget.GenPollText(lambda: 1 / 0)
    wait_for(g)
    assert g.pieces(NO_CTX) == [Piece("!")]
    g = widget.GenPollText(lambda: 42)  # not a string or a Text
    wait_for(g)
    assert g.pieces(NO_CTX) == [Piece("!")]
    with pytest.raises(ValueError, match="color"):
        Text("x", color="red")


def test_genpolltext_skips_a_poll_while_one_runs():
    gate = threading.Event()
    calls = []

    def slow():
        calls.append(1)
        gate.wait(2)
        return "done"

    g = widget.GenPollText(slow)
    g.poll()
    g.poll()  # the first is still running: skipped
    gate.set()
    for _ in range(200):
        if g.changed:
            break
        time.sleep(0.01)
    assert calls == [1] and g.pieces(NO_CTX) == [Piece("done")]


class FakeWifi:
    def __init__(self, status):
        self.value = status
        self.address: Any = None
        self.set_power: Any = None

    def status(self, interface):
        return self.value


def test_wlan(monkeypatch):
    from macintile.widget import wlan

    w = widget.Wlan(format="{essid} {percent:2.0%} {rssi}")
    backend = FakeWifi(WifiStatus(True, True, "home", -60))
    monkeypatch.setattr(wlan, "_backend", backend)
    w.poll()
    assert w.pieces(NO_CTX) == [Piece("home 80% -60")]
    backend.value = WifiStatus(True, False, "", 0)
    w.poll()
    assert w.pieces(NO_CTX) == [Piece("Disconnected")]
    backend.value = WifiStatus(False, False, "", 0)
    w.poll()
    assert w.pieces(NO_CTX) == [Piece("Wi-Fi off")]
    assert wlan.quality(-30) == 1 and wlan.quality(-110) == 0
    with pytest.raises(ValueError, match="format"):
        widget.Wlan(format="{nope}")


def test_broken_widget_shows_a_mark():
    class Broken(widget.Widget):
        def pieces(self, ctx):
            raise RuntimeError("boom")

    assert Broken().safe_pieces(NO_CTX) == [Piece("!")]


# -- options and config ------------------------------------------------------


def test_widget_defaults_fill_unset_options():
    a = widget.TextBox("a", fontsize=20)
    a.configure({"fontsize": 11, "foreground": "#000", "font": "Menlo"})
    assert (a.fontsize, a.font) == (20, "Menlo")  # its own option wins
    assert a.foreground == (0.0, 0.0, 0.0, 1.0)
    with pytest.raises(ValueError, match="unknown option"):
        a.configure({"colour": "#fff"})


def test_bad_options_fail():
    with pytest.raises(ValueError, match="foreground"):
        widget.TextBox("a", foreground="red")
    with pytest.raises(ValueError, match="highlight_method"):
        widget.GroupBox(highlight_method="line")
    with pytest.raises(ValueError, match="fmt"):
        widget.CurrentLayout(fmt="{nope}")
    with pytest.raises(ValueError, match="not a widget"):
        Bar(cast(Any, ["x"]))
    with pytest.raises(ValueError, match="size"):
        Bar([], 0)
    with pytest.raises(ValueError, match="not a Bar"):
        ScreenSpec(top=cast(Any, "bar"))


@pytest.mark.parametrize(
    "make",
    [
        widget.Clock,
        widget.Volume,
        widget.Battery,
        widget.Wlan,
        lambda **kw: widget.GenPollText(lambda: "", **kw),
        widget.VPN,
    ],
)
def test_update_interval_must_be_a_number(make):
    with pytest.raises(ValueError, match="update_interval must be a number"):
        make(update_interval="1")


@pytest.mark.parametrize(
    "option, bad",
    [("font", 5), ("fontsize", "13"), ("fontsize", -3), ("padding", "6")],
)
def test_bad_font_and_padding_fail(option, bad):
    with pytest.raises(ValueError, match=f"TextBox: {option} must be"):
        widget.TextBox("a", **{option: bad})
    with pytest.raises(ValueError, match=f"TextBox: {option} must be"):
        widget.TextBox("a").configure({option: bad})


def test_groupbox_spacing_must_be_a_number():
    with pytest.raises(ValueError, match="GroupBox: spacing must be"):
        widget.GroupBox(spacing=cast(Any, "4"))


def test_config_bad_affinity_and_float_rules(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile.config import Group\n"
        "groups = [Group('a', screen_affinity='x'), Group('b')]\n"
        "float_rules = [1]\n"
    )
    with pytest.raises(ConfigError) as e:
        confreader.load(path)
    assert "group 'a': screen_affinity must be a whole number" in str(e.value)
    assert "float_rules[0]: not a Match: 1" in str(e.value)


def test_config_with_bars(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile import bar, widget\n"
        "from macintile.config import Screen\n"
        "widget_defaults = dict(fontsize=11)\n"
        "screens = [Screen(top=bar.Bar([widget.GroupBox()], 22)), Screen()]\n"
    )
    cfg = confreader.load(path)
    assert len(cfg.screens) == 2 and cfg.screens[1].top is None
    top = cfg.screens[0].top
    assert top is not None and top.size == 22
    assert top.widgets[0].fontsize == 11


def test_config_with_a_bottom_bar(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile import bar, widget\n"
        "from macintile.config import Screen\n"
        "widget_defaults = dict(fontsize=11)\n"
        "screens = [Screen(\n"
        "    top=bar.Bar([widget.GroupBox()]),\n"
        "    bottom=bar.Bar([widget.Clock()], 20),\n"
        ")]\n"
    )
    screen = confreader.load(path).screens[0]
    assert list(screen.bars) == ["top", "bottom"]
    assert screen.bottom is not None and screen.bottom.size == 20
    assert screen.bottom.widgets[0].fontsize == 11
    assert list(ScreenSpec(bottom=Bar([])).bars) == ["bottom"]
    with pytest.raises(ValueError, match="bottom is not a Bar"):
        ScreenSpec(bottom=cast(Any, "bar"))


def test_screen_wallpaper(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    pic = tmp_path / "pic.png"
    pic.write_bytes(b"")
    screen = ScreenSpec(wallpaper="~/pic.png")
    assert screen.wallpaper == str(pic) and screen.wallpaper_mode == "fill"
    assert ScreenSpec().wallpaper is None
    with pytest.raises(ValueError, match="wallpaper_mode must be one of"):
        ScreenSpec(wallpaper=str(pic), wallpaper_mode="tile")
    with pytest.raises(ValueError, match="wallpaper must be a path"):
        ScreenSpec(wallpaper=cast(Any, 3))


def test_config_with_a_missing_wallpaper(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile.config import Screen\n"
        f"screens = [Screen(wallpaper={str(tmp_path / 'nope.png')!r})]\n"
    )
    with pytest.raises(ConfigError, match="no wallpaper at"):
        confreader.load(path)


def test_config_bad_widget_defaults(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile import bar, widget\n"
        "from macintile.config import Screen\n"
        "widget_defaults = dict(size=11)\n"
        "screens = [Screen(top=bar.Bar([widget.Clock()]))]\n"
    )
    with pytest.raises(ConfigError, match="unknown option"):
        confreader.load(path)


def test_default_config_has_no_bar():
    from macintile import default_config

    assert confreader.load(default_config.__file__).screens == []


def test_panel_goes_under_the_widget_inside_the_display():
    from macintile.native.menubaritem import panel_position

    frame = Rect(0, 0, 1500, 1000)
    panel = Rect(900, 0, 260, 360)  # where the app put it
    assert panel_position(panel, Rect(300, 0, 80, 30), frame) == (300, 30)
    # near the right edge: moved left to stay on the display
    assert panel_position(panel, Rect(1400, 0, 80, 30), frame) == (1240, 30)
    # on a bottom bar: over the widget
    assert panel_position(panel, Rect(300, 970, 80, 30), frame) == (300, 610)


class SettingsWM:
    """A window manager that records popups and Settings pages."""

    def __init__(self):
        self.shown = []
        self.styles = []
        self.pages = []

    def show_popup(self, entries, style=None):
        self.shown.append(entries)
        self.styles.append(style)

    def open_settings(self, page=""):
        self.pages.append(page)


def titles(entries):
    from macintile.popup import Item

    return [e.title if isinstance(e, Item) else "-" for e in entries]


def test_wlan_click_shows_its_own_menu(monkeypatch):
    from macintile.native.wifi import Address, WifiStatus
    from macintile.widget import wlan

    backend = FakeWifi(WifiStatus(True, True, "home", -60))
    backend.address = lambda name: Address("10.0.0.5", "10.0.0.1")
    powered = []
    backend.set_power = lambda on, name: powered.append(on)
    monkeypatch.setattr(wlan, "_backend", backend)
    wm = SettingsWM()
    c = cast(Context, SimpleNamespace(wm=wm))
    w = widget.Wlan()
    w.click(c, None, 3)  # right click: nothing
    w.click(c, None, 1)
    (menu,) = wm.shown
    assert titles(menu) == [
        "Wi-Fi",
        "-",
        "home",
        "Signal: 80% (-60 dBm)",
        "IP Address: 10.0.0.5",
        "Router: 10.0.0.1",
        "-",
        "Wi-Fi Settings…",
    ]
    assert menu[0].checked and menu[2].checked and menu[2].action is None
    menu[0].action()
    menu[-1].action()
    assert powered == [False] and wm.pages == ["wifi"]
    backend.value = WifiStatus(False, False, "", 0)
    assert titles(w.menu(wm)) == ["Wi-Fi", "-", "Wi-Fi Settings…"]
    backend.value = WifiStatus(True, False, "", 0)
    assert "Not Connected" in titles(w.menu(wm))


def test_option_alternates_are_left_out_of_menu_copies():
    from macintile.native.menubaritem import alternate

    # (key char, virtual key, modifiers), as Accessibility reports them
    assert alternate((None, None, 0), (None, None, 10))  # Restart… / Restart
    assert alternate(("Q", None, 1), ("Q", None, 3))  # Log Out… / Log Out
    assert alternate(("⎋", 53, 2), ("⎋", 53, 3))  # Force Quit… / ... App
    assert not alternate((None, None, 0), (None, None, 0))  # Sleep, Restart…
    assert not alternate(("Q", None, 4), ("Q", None, 1))  # Lock, Log Out…
    # Recent Items: an app (no Command), then its Command alternate
    assert alternate((None, None, 8), (None, None, 0))
    # a heading, then an app: losing Command is no alternate
    assert not alternate((None, None, 0), (None, None, 8))
    assert not alternate((None, None, 8), (None, None, 8))  # two apps
    # only without a shortcut: with one, gaining Command alone is not
    assert not alternate(("W", 13, 8), ("W", 13, 0))


def test_apple_logo_is_a_menu_of_the_apple_menu(monkeypatch):
    from macintile.native import menubaritem
    from macintile.popup import Item

    opened = []
    wm = SettingsWM()
    wm.open_apple_menu = lambda: opened.append(1)  # type: ignore[attr-defined]
    c = cast(Context, SimpleNamespace(wm=wm))
    logo = widget.AppleLogo(popup=TerminalStyle())
    assert isinstance(logo, widget.Menu)
    assert logo.pieces(c) == [Piece("\uf8ff")]
    entry = menubaritem.Entry("About This Mac", True, False, "el", [])
    monkeypatch.setattr(menubaritem, "apple_menu", lambda: "apple")
    monkeypatch.setattr(menubaritem, "read_menu", lambda item: [entry])
    logo.click(c, None, 3)
    assert wm.shown == []
    logo.click(c, None, 1)  # the front app's Apple menu, read now
    ((about,),), (style,) = wm.shown, wm.styles
    assert isinstance(about, Item) and about.title == "About This Mac"
    assert isinstance(style, TerminalStyle)
    assert opened == []
    # nothing to read (no app in front, or a menu made as it opens): the
    # real Apple menu, as before AppleLogo was a Menu
    monkeypatch.setattr(menubaritem, "read_menu", lambda item: [])
    logo.click(c, None, 1)
    monkeypatch.setattr(menubaritem, "apple_menu", lambda: None)
    logo.click(c, None, 1)
    assert opened == [1, 1] and len(wm.shown) == 1


def test_apple_logo_as_a_start_button():
    logo = widget.AppleLogo([Picture("/flag.png", size=20), " Start"])
    assert logo.pieces(NO_CTX) == [pic("/flag.png", 20.0), Piece(" Start")]
    with pytest.raises(ValueError, match="AppleLogo"):
        widget.AppleLogo(cast(Any, 5))


class FakeMenuBar:
    """Stands in for ``native.menubaritem``: each app's menu titles."""

    def __init__(self, front, menus, paths=None):
        self.front: Any = front
        self.menus = menus
        self.paths = paths or {}
        self.reads = 0
        self.took = 0.0  # seconds a slow app takes: see `slow_app`

    def front_pid(self):
        return self.front

    def menu_titles(self, pid):
        self.reads += 1
        return list(self.menus[pid])

    def app_path(self, pid):
        return self.paths.get(pid)


FINDER = ["Apple", "Finder", "File", "Edit", "View", "Go", "Window", "Help"]
TERMINAL = ["Apple", "Terminal", "Shell", "Edit", "Window", "Help"]


def test_app_menu_shows_the_front_apps_menus(monkeypatch):
    from macintile.widget import appmenu

    backend = FakeMenuBar(10, {10: FINDER, 20: TERMINAL})
    monkeypatch.setattr(appmenu, "_backend", backend)
    m = widget.AppMenu()
    pieces = m.pieces(NO_CTX)
    # no Apple menu, no app name (that is AppName)
    assert [p.text for p in pieces] == FINDER[2:]
    assert not any(p.bold for p in pieces)
    assert pieces[0] == Piece("File", key=(10, 2, "File"), pad=7)
    backend.front = 20  # another app in front: its menus, at once
    assert [p.text for p in m.pieces(NO_CTX)] == TERMINAL[2:]


def test_app_name_shows_the_front_apps_name(monkeypatch):
    from macintile.widget import appmenu

    backend = FakeMenuBar(10, {10: FINDER, 20: TERMINAL})
    monkeypatch.setattr(appmenu, "_backend", backend)
    n = widget.AppName()
    assert n.anchor_piece  # its menu opens under it
    assert n.pieces(NO_CTX) == [
        Piece("Finder", key=(10, 1, "Finder"), bold=True)
    ]
    backend.front = 20
    assert widget.AppName(bold=False).pieces(NO_CTX) == [
        Piece("Terminal", key=(20, 1, "Terminal"))
    ]
    backend.menus[30] = ["Apple", ""]  # its name empty: nothing
    backend.front = 30
    assert n.pieces(NO_CTX) == []
    backend.menus[40] = []  # no menu bar (not answering): nothing
    backend.front = 40
    assert n.pieces(NO_CTX) == []


def test_app_name_and_app_menu_share_one_read(monkeypatch):
    from macintile.widget import appmenu

    backend = FakeMenuBar(10, {10: FINDER})
    monkeypatch.setattr(appmenu, "_backend", backend)
    n, m = widget.AppName(), widget.AppMenu()
    n.pieces(NO_CTX)
    m.pieces(NO_CTX)
    n.poll()
    m.poll()
    assert backend.reads == 1


def test_app_name_icon(monkeypatch):
    from macintile.widget import appmenu

    paths = {10: "/System/Library/CoreServices/Finder.app", 20: "/bin/zsh"}
    backend = FakeMenuBar(10, {10: FINDER, 20: TERMINAL}, paths)
    monkeypatch.setattr(appmenu, "_backend", backend)
    own = widget.AppName(icon=True, fontsize=12)
    icon, name = own.pieces(NO_CTX)
    # the app's own icon, a bit taller than the text, then its name
    assert icon.image == Icon("app", paths[10], 15)
    assert icon.key == name.key == (10, 1, "Finder")
    assert (name.text, name.bold) == (" Finder", True)
    face = Picture("/i/finder.png", size=16, pixelated=True)
    mapped = widget.AppName(icon={"Finder": face}, fontsize=12)
    assert mapped.pieces(NO_CTX)[0].image == face.icon(16)  # the table's
    backend.front = 20  # not in the table (and no .app): its own
    assert mapped.pieces(NO_CTX)[0].image == Icon("app", "/bin/zsh", 15)
    backend.paths = {}  # its app unknown: the name alone
    backend.front = 30
    backend.menus[30] = TERMINAL
    assert [p.text for p in mapped.pieces(NO_CTX)] == ["Terminal"]


def test_app_name_bad_icon():
    with pytest.raises(ValueError, match="icon"):
        widget.AppName(icon=cast(Any, "finder.png"))
    with pytest.raises(ValueError, match="Picture"):
        widget.AppName(icon=cast(Any, {"Finder": "finder.png"}))


def test_app_menu_reads_titles_only_on_a_switch_or_when_stale(monkeypatch):
    from macintile.widget import appmenu

    backend = FakeMenuBar(10, {10: FINDER})
    monkeypatch.setattr(appmenu, "_backend", backend)
    m = widget.AppMenu()
    m.pieces(NO_CTX)
    m.pieces(NO_CTX)
    m.poll()
    assert backend.reads == 1
    monkeypatch.setattr(appmenu, "REFRESH", 0.0)
    m.poll()  # the app may have changed its menus
    assert backend.reads == 2


def slow_app(monkeypatch, titles):
    """App 10 takes 0.2 s to answer, Finder (20) none; and the clock."""
    from macintile.widget import appmenu

    now = [100.0]
    monkeypatch.setattr(appmenu, "_clock", lambda: now[0])
    backend = FakeMenuBar(10, {10: titles, 20: FINDER})
    backend.took = 0.2
    read = backend.menu_titles

    def menu_titles(pid):
        now[0] += backend.took if pid == 10 else 0.0
        return read(pid)

    monkeypatch.setattr(backend, "menu_titles", menu_titles)
    monkeypatch.setattr(appmenu, "_backend", backend)
    return backend, now


def test_app_menu_leaves_a_hung_app_alone_longer_and_longer(monkeypatch):
    backend, now = slow_app(monkeypatch, [])
    m = widget.AppMenu()
    assert m.pieces(NO_CTX) == []  # it gave up waiting: no menus
    read_at = [now[0]]
    for _ in range(1000):  # polled every 0.1 s, 100 s
        now[0] += 0.1
        before = backend.reads
        m.poll()
        if backend.reads > before:
            read_at.append(now[0])
    waits = [b - a for a, b in itertools.pairwise(read_at)]
    assert waits == pytest.approx([1, 2, 4, 8, 16, 30, 30], abs=0.4)


def test_app_menu_shows_a_starting_app_soon(monkeypatch):
    backend, now = slow_app(monkeypatch, [])
    m = widget.AppMenu()
    assert m.pieces(NO_CTX) == []  # still starting: slow, and no menus yet
    backend.took, backend.menus[10] = 0.0, TERMINAL
    now[0] += 1.1
    m.poll()
    assert [p.text for p in m.pieces(NO_CTX)] == TERMINAL[2:]


def test_app_menu_reads_an_app_without_titles_again_soon(monkeypatch):
    backend, now = slow_app(monkeypatch, [])
    backend.took = 0.0  # quick to answer, but its menus aren't there yet
    m = widget.AppMenu()
    assert m.pieces(NO_CTX) == []
    backend.menus[10] = TERMINAL
    now[0] += 1.1
    m.poll()
    assert [p.text for p in m.pieces(NO_CTX)] == TERMINAL[2:]


def test_app_menu_keeps_a_slow_apps_menus(monkeypatch):
    backend, now = slow_app(monkeypatch, TERMINAL)
    m = widget.AppMenu()
    assert [p.text for p in m.pieces(NO_CTX)] == TERMINAL[2:]
    backend.front = 20
    assert [p.text for p in m.pieces(NO_CTX)] == FINDER[2:]
    backend.front = 10  # back while it is left alone: not read, but shown
    assert [p.text for p in m.pieces(NO_CTX)] == TERMINAL[2:]
    assert backend.reads == 2
    backend.menus[10] = []  # it hangs: what it had stays
    now[0] += 5.1
    m.poll()
    assert backend.reads == 3
    assert [p.text for p in m.pieces(NO_CTX)] == TERMINAL[2:]


def test_app_menu_shows_nothing_while_macintile_is_in_front(monkeypatch):
    import os

    from macintile.widget import appmenu

    backend = FakeMenuBar(10, {10: FINDER})
    monkeypatch.setattr(appmenu, "_backend", backend)
    m, n = widget.AppMenu(spacing=3), widget.AppName()
    pieces = m.pieces(NO_CTX)
    assert [p.text for p in pieces] == FINDER[2:]
    assert pieces[0].pad == 3
    backend.front = os.getpid()  # an empty group: macintile in front
    assert m.pieces(NO_CTX) == []  # Finder's menus would act on Finder
    assert n.pieces(NO_CTX) == []
    backend.front = 10  # back to the app: its menus again
    assert len(m.pieces(NO_CTX)) == len(FINDER) - 2
    backend.front = None  # no front app for a moment: keep them
    assert len(m.pieces(NO_CTX)) == len(FINDER) - 2
    assert [p.text for p in n.pieces(NO_CTX)] == ["Finder"]


def test_app_menu_and_app_name_click_opens_that_menu(monkeypatch):
    from macintile.widget import appmenu

    monkeypatch.setattr(appmenu, "_backend", FakeMenuBar(10, {10: FINDER}))
    opened = []
    wm = SimpleNamespace(open_app_menu=lambda *a: opened.append(a))
    c = cast(Context, SimpleNamespace(wm=wm))
    m, n = widget.AppMenu(), widget.AppName()
    assert m.anchor_piece  # its menus open under their titles
    m.click(c, (10, 3, "Edit"), 3)
    m.click(c, None, 1)
    m.click(c, (10, 3, "Edit"), 1)
    n.click(c, (10, 1, "Finder"), 1)
    assert opened == [(10, 3, "Edit"), (10, 1, "Finder")]


def test_app_menu_bad_spacing():
    with pytest.raises(ValueError, match="spacing"):
        widget.AppMenu(spacing=-1)
    with pytest.raises(ValueError, match="spacing"):
        widget.AppMenu(spacing=cast(Any, True))


def test_bold_pieces_are_measured_bold():
    def bold_wide(text, w=None, bold=False):
        return (12.0 if bold else 10.0) * len(text)

    w = widget.TextBox("x")
    pieces = [Piece("ab", bold=True), Piece("cd", pad=1)]
    lay = layout([Block(0, w, pieces)], [(0, 200)], bold_wide)
    a, b = lay.placed
    assert (a.x, a.w) == (6, 24) and (b.x, b.w) == (30, 22)
    _, texts, _ = _drawing([w], lay)
    assert [t.bold for t in texts] == [True, False]


class FakeBattery:
    def __init__(self, status):
        self.value: Any = status

    def status(self):
        return self.value


def test_battery(monkeypatch):
    from macintile.native.battery import BatteryStatus
    from macintile.widget import battery

    backend = FakeBattery(BatteryStatus(0.5, False, False, False, 95))
    monkeypatch.setattr(battery, "_backend", backend)
    b = widget.Battery(format="{char} {percent:2.0%} {hour}:{min:02d}")
    b.poll()
    assert b.pieces(NO_CTX) == [Piece("V 50% 1:35")]
    backend.value = BatteryStatus(0.05, False, False, False, -1)
    b.poll()
    assert b.pieces(NO_CTX) == [Piece("V 5% 0:00")]  # no colour of its own
    backend.value = BatteryStatus(0.7, True, False, True, 30)
    b.poll()
    assert b.pieces(NO_CTX)[0].text.startswith("^ 70%")
    backend.value = BatteryStatus(1.0, False, True, True, -1)
    b.poll()
    assert b.pieces(NO_CTX)[0].text.startswith("= 100%")
    backend.value = None  # no battery
    b.poll()
    assert b.pieces(NO_CTX) == []


def test_battery_click_shows_its_own_menu(monkeypatch):
    from macintile.native.battery import BatteryStatus
    from macintile.widget import battery

    backend = FakeBattery(BatteryStatus(0.5, False, False, False, 95))
    monkeypatch.setattr(battery, "_backend", backend)
    wm = SettingsWM()
    b = widget.Battery()
    b.click(cast(Context, SimpleNamespace(wm=wm)), None, 1)
    (menu,) = wm.shown
    assert titles(menu) == [
        "Battery: 50%",
        "Power Source: Battery",
        "1:35 remaining",
        "-",
        "Battery Settings…",
    ]
    menu[-1].action()
    assert wm.pages == ["battery"]
    states = [
        (
            BatteryStatus(0.5, True, False, True, 65),
            "Charging: 1:05 until full",
        ),
        (BatteryStatus(0.5, True, False, True, -1), "Charging"),
        (BatteryStatus(1.0, False, True, True, -1), "Fully Charged"),
        (BatteryStatus(0.8, False, False, True, -1), "Not Charging"),
        (
            BatteryStatus(0.5, False, False, False, -1),
            "Estimating time remaining",
        ),
    ]
    for status, text in states:
        backend.value = status
        assert titles(b.menu(wm))[2] == text
    backend.value = None  # no battery
    assert titles(b.menu(wm)) == ["Battery Settings…"]


def test_toggle_menu_bar_hides_and_shows_the_bars():
    from macintile.bar.manager import BarManager, _Drawn

    class Window:
        hidden = False

        def set_hidden(self, hidden):
            self.hidden = hidden

    bars = BarManager(SimpleNamespace())
    windows = [Window(), Window()]
    for i, w in enumerate(windows):
        bars._drawn[(i, "top")] = _Drawn(Bar([]), cast(Any, w))
    bars.toggle()
    assert bars.hidden and all(w.hidden for w in windows)
    assert not bars.contains(0, 0)  # clicks there go to the menu bar
    bars.toggle()
    assert not bars.hidden and not any(w.hidden for w in windows)


class FakeBarWindow:
    """In place of BarWindow: remembers what was drawn."""

    def __init__(self, on_click):
        self.draws = []

    def set_hidden(self, hidden):
        pass

    def show(self, rect):
        pass

    def draw(self, *args):
        self.draws.append(args)


def synced_bars(monkeypatch, *bars):
    """A BarManager synced with one screen per bar, and its timers:
    (delay, function, args), not run."""
    from macintile.bar import manager

    timers = []
    monkeypatch.setattr(manager, "BarWindow", FakeBarWindow)
    monkeypatch.setattr(manager, "_measure", measure)
    monkeypatch.setattr(
        manager.runloop, "call_later", lambda *args: timers.append(args)
    )
    monkeypatch.setattr(manager.displays, "menu_bar_hidden", lambda: True)
    screens = [Screen(None, i, LAPTOP, LAPTOP) for i in range(len(bars))]
    for screen in screens:
        screen.bars = {"top": bar_geometry(LAPTOP, LAPTOP, 30, True, None)}
    wm = SimpleNamespace(
        config=SimpleNamespace(screens=[ScreenSpec(top=b) for b in bars]),
        screens=screens,
        groups=[],
        current_screen=screens[0],
        menu_bar_hidden=True,
    )
    m = manager.BarManager(wm)
    m.sync()
    return m, timers


def drawn_texts(bars, index):
    window = bars._drawn[(index, "top")].window
    return [[t.text for t in args[2]] for args in window.draws]


def test_a_bar_that_fails_to_draw_stops_neither_sync_nor_the_others(
    monkeypatch, caplog
):
    bad = widget.TextBox("bad")
    bad.padding = cast(Any, "6")
    bars, timers = synced_bars(
        monkeypatch, Bar([bad]), Bar([widget.TextBox("good")])
    )
    assert drawn_texts(bars, 0) == []
    assert drawn_texts(bars, 1) == [["good"]]
    assert "top bar of screen 0 failed" in caplog.text
    assert len(timers) == 1  # still ticking
    bad.padding = 6
    bars.redraw()
    assert drawn_texts(bars, 0) == [["bad"]]


def test_a_bad_update_interval_stops_only_its_own_widget(monkeypatch, caplog):
    class Counter(widget.Widget):
        def __init__(self, interval):
            super().__init__()
            self.update_interval = interval
            self.polls = 0

        def poll(self):
            self.polls += 1

    bad, good = Counter("1"), Counter(1.0)
    bars, timers = synced_bars(monkeypatch, Bar([bad, good]))
    assert (bad.polls, good.polls) == (1, 1)
    for _ in range(2):
        for w in (bad, good):
            bars._last_poll[id(w)] -= 10
        _, tick, generation = timers[-1]
        tick(generation)
    assert (bad.polls, good.polls) == (1, 3)
    assert len(timers) == 3  # one from sync, one from each tick
    assert caplog.text.count("update_interval must be a number") == 1


def test_a_decoration_whose_room_fails_takes_none(monkeypatch, caplog):
    class Broken(Decoration):
        def room(self, height):
            raise RuntimeError("boom")

        def draw(self, canvas, ctx):
            pass

    bars, _ = synced_bars(
        monkeypatch,
        Bar([widget.TextBox("a", decorations=[Broken()])]),
    )
    assert drawn_texts(bars, 0) == [["a"]]
    assert "room failed" in caplog.text


def test_volume(monkeypatch):
    from macintile.native.volume import VolumeStatus
    from macintile.widget import volume

    backend = FakeBattery(VolumeStatus(0.44, False))
    monkeypatch.setattr(volume, "_backend", backend)
    v = widget.Volume()
    v.poll()
    assert v.pieces(NO_CTX) == [Piece("vol 44%")]
    backend.value = VolumeStatus(0.44, True)
    v.poll()
    assert v.pieces(NO_CTX) == [Piece("muted")]
    backend.value = None
    v.poll()
    assert v.pieces(NO_CTX) == []


def test_level_cuts_the_range_into_equal_slices():
    from macintile.widget.base import level

    four = ["a", "b", "c", "d"]
    assert [level(four, f) for f in (0, 0.24, 0.25, 0.5, 0.74, 0.75)] == [
        "a",
        "a",
        "b",
        "c",
        "c",
        "d",
    ]
    assert level(four, 1.0) == "d"  # the top: the last, not past it
    assert level(four, 1.5) == "d" and level(four, -0.1) == "a"
    assert level(["only"], 0.3) == "only"
    assert level((), 0.5) == ""


def test_level_with_thresholds():
    from macintile.widget.base import level

    assert [level(["low", "ok"], f, [0.1]) for f in (0, 0.09, 0.1, 1)] == [
        "low",
        "low",
        "ok",
        "ok",
    ]
    three = ["a", "b", "c"]
    assert [level(three, f, [0.05, 0.6]) for f in (0.01, 0.3, 0.6)] == [
        "a",
        "b",
        "c",
    ]


@pytest.mark.parametrize(
    ("thresholds", "match"),
    [
        ([0.1, 0.2], "need 1"),  # two icons: one threshold
        ([], "need 1"),
        ([0.5, 0.2], "rise"),
        ([0], "between 0 and 1"),
        ([1.0], "between 0 and 1"),
        ("0.5", "list of numbers"),
    ],
)
def test_bad_thresholds(thresholds, match):
    with pytest.raises(ValueError, match=match):
        widget.Battery(icons=["low", "ok"], thresholds=thresholds)


@pytest.mark.parametrize("make", [widget.Battery, widget.Wlan, widget.Volume])
@pytest.mark.parametrize("bad", ["abc", 3, ["a", 1]])
def test_icons_must_be_a_list_of_strings(make, bad):
    with pytest.raises(ValueError, match="icons"):
        make(icons=bad)


def test_battery_icon(monkeypatch):
    from macintile.native.battery import BatteryStatus
    from macintile.widget import battery

    backend = FakeBattery(BatteryStatus(0.3, False, False, False, 95))
    monkeypatch.setattr(battery, "_backend", backend)
    b = widget.Battery(
        format="{icon} {percent:2.0%}", icons=["E", "L", "H", "F"]
    )
    b.poll()
    assert b.pieces(NO_CTX) == [Piece("L 30%")]
    backend.value = BatteryStatus(1.0, False, True, True, -1)
    b.poll()
    assert b.pieces(NO_CTX) == [Piece("F 100%")]
    backend.value = BatteryStatus(0.05, False, False, False, -1)
    b.poll()
    assert b.pieces(NO_CTX) == [Piece("E 5%")]
    # without icons, {icon} is empty
    plain = widget.Battery(format="[{icon}]")
    plain.poll()
    assert plain.pieces(NO_CTX)[0].text == "[]"


def test_wlan_icon(monkeypatch):
    from macintile.widget import wlan

    w = widget.Wlan(
        format="{icon}", icons=["1", "2", "3"], disconnected_message="x"
    )
    backend = FakeWifi(WifiStatus(True, True, "home", -60))  # 80%
    monkeypatch.setattr(wlan, "_backend", backend)
    w.poll()
    assert w.pieces(NO_CTX) == [Piece("3")]
    backend.value = WifiStatus(True, True, "home", -85)  # 30%
    w.poll()
    assert w.pieces(NO_CTX) == [Piece("1")]
    backend.value = WifiStatus(True, False, "", 0)
    w.poll()
    assert w.pieces(NO_CTX) == [Piece("x")]


def test_volume_icon(monkeypatch):
    from macintile.native.volume import VolumeStatus
    from macintile.widget import volume

    backend = FakeBattery(VolumeStatus(0.0, False))
    monkeypatch.setattr(volume, "_backend", backend)
    v = widget.Volume(
        format="{icon}", icons=["lo", "mid", "hi"], mute_message="M"
    )
    v.poll()
    assert v.pieces(NO_CTX) == [Piece("lo")]  # silent but not muted
    backend.value = VolumeStatus(0.5, False)
    v.poll()
    assert v.pieces(NO_CTX) == [Piece("mid")]
    backend.value = VolumeStatus(1.0, False)
    v.poll()
    assert v.pieces(NO_CTX) == [Piece("hi")]
    backend.value = VolumeStatus(1.0, True)
    v.poll()
    assert v.pieces(NO_CTX) == [Piece("M")]


def pic(path, size=16.0, alpha=1.0):
    """The piece a Picture becomes (size 16: the default, from the
    default fontsize 13)."""
    return Piece(path, image=Icon("file", path, size, None, alpha))


def test_picture():
    p = Picture("~/b.png", size=20, alpha=0.5)
    assert "~" not in p.path and p.size == 20.0 and p.alpha == 0.5
    assert p == Picture("~/b.png", size=20, alpha=0.5)
    assert p.faded(0.4).alpha == 0.2
    for bad in (
        dict(path=""),
        dict(path="/b.png", size=0),
        dict(path="/b.png", size=True),
        dict(path="/b.png", alpha=1.5),
    ):
        with pytest.raises(ValueError, match="Picture"):
            Picture(**cast(Any, bad))


def test_format_pieces_puts_labels_where_their_fields_are():
    from macintile.widget.base import format_pieces

    red = (1.0, 0.0, 0.0, 1.0)
    b = Picture("/b.png")
    fields = {"char": b, "percent": 0.4}
    assert format_pieces("{char}", fields, 16) == [pic("/b.png")]
    assert format_pieces("{char} {percent:2.0%}", fields, 16) == [
        pic("/b.png"),
        Piece(" 40%"),
    ]
    assert format_pieces("{percent:2.0%} {char}", fields, 16) == [
        Piece("40% "),
        pic("/b.png"),
    ]
    fields = {"char": Text("low", color="#f00"), "percent": 0.4}
    assert format_pieces("[{char}]", fields, 16) == [
        Piece("["),
        Piece("low", red),
        Piece("]"),
    ]


def test_battery_labels(monkeypatch):
    from macintile.native.battery import BatteryStatus
    from macintile.widget import battery

    plug, batt = Picture("/plug.png", size=20), Picture("/batt.png", size=20)
    backend = FakeBattery(BatteryStatus(0.3, False, False, False, 95))
    monkeypatch.setattr(battery, "_backend", backend)
    b = widget.Battery(
        format="{char}",
        charge_char=plug,
        full_char=plug,
        not_charging_char=plug,
        discharge_char=batt,
    )
    b.poll()
    assert b.pieces(NO_CTX) == [pic("/batt.png", 20.0)]  # on battery
    for status in (
        BatteryStatus(0.3, True, False, True, 60),  # charging
        BatteryStatus(1.0, False, True, True, -1),  # full
        BatteryStatus(0.8, False, False, True, -1),  # held at 80%
    ):
        backend.value = status
        b.poll()
        assert b.pieces(NO_CTX) == [pic("/plug.png", 20.0)]


def test_battery_icons_by_level_with_thresholds(monkeypatch):
    from macintile.native.battery import BatteryStatus
    from macintile.widget import battery

    red = (1.0, 0.0, 0.0, 1.0)
    backend = FakeBattery(BatteryStatus(0.05, False, False, False, 10))
    monkeypatch.setattr(battery, "_backend", backend)
    b = widget.Battery(
        format="{icon} {percent:2.0%}",
        icons=[Text("low", color="#f00"), Picture("/ok.png")],
        thresholds=[0.1],
    )
    b.poll()
    assert b.pieces(NO_CTX) == [Piece("low", red), Piece(" 5%")]
    backend.value = BatteryStatus(0.5, False, False, False, 100)
    b.poll()
    assert b.pieces(NO_CTX) == [pic("/ok.png"), Piece(" 50%")]


def test_a_field_holding_a_picture_takes_no_format_spec():
    with pytest.raises(ValueError, match=r"\{char\} may hold"):
        widget.Battery(format="{char:>3}", charge_char=Picture("/p.png"))
    with pytest.raises(ValueError, match=r"\{icon\} may hold"):
        widget.Volume(format="{icon!r}", icons=[Text("x")])
    widget.Battery(format="{char:>3}")  # text only: fine
    with pytest.raises(ValueError, match="charge_char"):
        widget.Battery(charge_char=cast(Any, 3))


def test_volume_labels(monkeypatch):
    from macintile.native.volume import VolumeStatus
    from macintile.widget import volume

    backend = FakeBattery(VolumeStatus(0.4, False))
    monkeypatch.setattr(volume, "_backend", backend)
    v = widget.Volume(
        format="{icon}",
        icons=[Picture("/s.png", size=20)],
        mute_message=Picture("/m.png", size=20),
    )
    v.poll()
    assert v.pieces(NO_CTX) == [pic("/s.png", 20.0)]
    backend.value = VolumeStatus(0.4, True)
    v.poll()
    assert v.pieces(NO_CTX) == [pic("/m.png", 20.0)]
    hidden = widget.Volume(mute_message="")  # an empty text: nothing
    hidden.poll()
    assert hidden.pieces(NO_CTX) == []


def test_wlan_labels(monkeypatch):
    from macintile.widget import wlan

    backend = FakeWifi(WifiStatus(True, True, "home", -60))
    monkeypatch.setattr(wlan, "_backend", backend)
    w = widget.Wlan(
        format="{icon}",
        icons=[Picture("/1.png"), Picture("/2.png")],
        disconnected_message=Picture("/d.png"),
        off_message=Picture("/o.png"),
    )
    w.poll()
    assert w.pieces(NO_CTX) == [pic("/2.png")]  # 80%: the strong one
    backend.value = WifiStatus(True, False, "", 0)
    w.poll()
    assert w.pieces(NO_CTX) == [pic("/d.png")]
    backend.value = WifiStatus(False, False, "", 0)
    w.poll()
    assert w.pieces(NO_CTX) == [pic("/o.png")]


def test_format_pieces_takes_field_text_as_text():
    """A network's name is text, whatever is in it: not taken for
    anything of the format's."""
    from macintile.widget.base import format_pieces

    odd = "a\x000\x00b {char}"
    fields = {"essid": odd, "char": Picture("/p.png"), "w": 6}
    assert format_pieces("{essid}", fields, 16) == [Piece(odd)]
    assert format_pieces("{essid!r}|{{x}}", fields, 16) == [
        Piece(repr(odd) + "|{x}")
    ]
    assert format_pieces("[{w:>{w}}]", fields, 16) == [Piece("[     6]")]
    assert format_pieces("{char}{char}", fields, 16) == [
        pic("/p.png"),
        pic("/p.png"),
    ]


def test_wlan_shows_any_network_name(monkeypatch):
    from macintile.widget import wlan

    name = "evil\x000\x00net"
    backend = FakeWifi(WifiStatus(True, True, name, -60))
    monkeypatch.setattr(wlan, "_backend", backend)
    w = widget.Wlan(format="{essid}")
    w.poll()
    assert w.pieces(NO_CTX) == [Piece(name)]


def test_relative_picture_paths_are_from_the_config_folder(
    tmp_path, monkeypatch
):
    from macintile import paths

    monkeypatch.chdir("/")
    monkeypatch.setattr(paths, "_config_dir", tmp_path)
    assert Picture("icons/b.png").path == str(tmp_path / "icons" / "b.png")
    assert widget.Image("b.png").value == str(tmp_path / "b.png")
    assert Picture("/abs/b.png").path == "/abs/b.png"
    assert Picture("~/b.png").path.startswith(os.path.expanduser("~"))


def test_loading_a_config_sets_its_folder(tmp_path):
    from macintile import confreader, paths

    cfg = tmp_path / "config.py"
    cfg.write_text(
        "from macintile.widget import Picture\nP = Picture('a.png')\n"
    )
    try:
        confreader.load(cfg)
        assert paths.config_dir() == tmp_path
        assert paths.resolve("a.png") == str(tmp_path / "a.png")
    finally:
        paths.set_config_dir(None)


def test_textbox_and_genpolltext_show_pictures():
    t = widget.TextBox([Picture("/a.png"), " hi"])
    assert t.pieces(NO_CTX) == [pic("/a.png"), Piece(" hi")]
    with pytest.raises(ValueError, match="TextBox"):
        widget.TextBox(cast(Any, [1]))


def test_control_center_shows_settings_pages():
    from macintile.native.settings import PAGES

    wm = SettingsWM()
    widget.ControlCenter().click(
        cast(Context, SimpleNamespace(wm=wm)), None, 1
    )
    (menu,) = wm.shown
    for entry in menu:
        if getattr(entry, "action", None):
            entry.action()
    assert wm.pages == [
        "wifi",
        "bluetooth",
        "sound",
        "displays",
        "focus",
        "battery",
        "control_center",
        "",
    ]
    assert set(wm.pages) == set(PAGES)  # every page, each one known


class FakeSound:
    """The volume backend: records what the menu sets."""

    def __init__(self):
        from macintile.native.volume import Output, VolumeStatus

        self.calls = []
        self.value: VolumeStatus | None = VolumeStatus(0.5, False)
        self.devices = [
            Output(1, "Speakers", True),
            Output(2, "Headset", False),
        ]

    def status(self):
        return self.value

    def outputs(self):
        return self.devices

    def set_volume(self, v):
        self.calls.append(("volume", v))

    def set_muted(self, m):
        self.calls.append(("muted", m))

    def set_output(self, d):
        self.calls.append(("output", d))


def test_volume_click_shows_its_own_menu(monkeypatch):
    from macintile.popup import Item, Separator, Slider
    from macintile.widget import volume

    sound = FakeSound()
    monkeypatch.setattr(volume, "_backend", sound)
    wm = SettingsWM()
    widget.Volume().click(cast(Context, SimpleNamespace(wm=wm)), None, 1)
    (menu,) = wm.shown
    slider, mute, sep, heading, speakers, headset, sep2, settings = menu
    assert isinstance(slider, Slider) and slider.value == 0.5
    assert mute.title == "Mute" and not mute.checked
    assert isinstance(sep, Separator) and isinstance(sep2, Separator)
    assert heading == Item("Output")  # a heading: nothing to run
    assert speakers.title == "Speakers" and speakers.checked
    assert headset.title == "Headset" and not headset.checked
    slider.on_change(0.25)
    mute.action()
    headset.action()
    settings.action()
    assert sound.calls == [("volume", 0.25), ("muted", True), ("output", 2)]
    assert wm.pages == ["sound"]


def test_volume_menu_without_a_settable_output(monkeypatch):
    from macintile.popup import Item
    from macintile.widget import volume

    sound = FakeSound()
    sound.value = None
    sound.devices = []
    monkeypatch.setattr(volume, "_backend", sound)
    menu = widget.Volume().menu(SettingsWM())
    assert [e.title for e in menu if isinstance(e, Item)] == [
        "Sound Settings…"
    ]


def test_a_second_click_closes_a_panel():
    from macintile.native.menubaritem import _Panel, closing_click

    battery = _Panel("battery", 7, (0, 0), (0, 33), seen=10.0)
    # still open (an app that leaves it open on a click elsewhere): close
    assert closing_click(battery, "battery", True, now=12.0) == "close"
    # closed a moment ago, by this click (Control Center): leave it closed
    assert closing_click(battery, "battery", False, now=10.1) == "closed"
    # closed long ago: open it again
    assert closing_click(battery, "battery", False, now=12.0) is None
    # another item of the same app (sound, while battery's was open): open
    assert closing_click(battery, "sound", False, now=10.1) is None
    assert closing_click(None, "battery", False) is None


def test_a_panel_stays_under_the_widget_while_open():
    from macintile.native.menubaritem import _Panel, follow

    frame = Rect(0, 0, 1500, 1000)
    widget = Rect(300, 0, 80, 30)
    vpn = _Panel("vpn", 7, (900, 30), (300, 30), 10.0, 10.0, widget, frame)
    # where it should be: left alone
    assert follow(vpn, Rect(300, 30, 260, 360), now=20.0) is None
    # the app still placing it just after it appeared: back under the
    # widget, and the app's place stays the one it first had
    assert follow(vpn, Rect(905, 30, 260, 360), now=10.3) == (300, 30)
    assert vpn.origin == (900, 30)
    # long after (the app changed it, as on connecting): back under the
    # widget, and the app's new place is the one to close it from
    assert follow(vpn, Rect(700, 30, 260, 360), now=20.0) == (300, 30)
    assert vpn.origin == (700, 30)
    # it grew wider near the display's edge: moved left to stay on it
    vpn.anchor = Rect(1400, 0, 80, 30)
    assert follow(vpn, Rect(1400, 30, 400, 360), now=21.0) == (1100, 30)


def test_clearing_the_image_cache_reads_files_again(tmp_path):
    """A config reload clears the cache: a file made (or changed) since
    is read, not the old failure kept."""
    from macintile.native import image as images

    path = str(tmp_path / "late.png")
    icon = Icon("file", path, 16.0)
    assert images.image(icon) is None  # not there yet
    (tmp_path / "late.png").write_bytes(
        bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
            "1f15c4890000000d49444154789c6360000002000001e221bc33000000"
            "0049454e44ae426082"
        )
    )
    assert images.image(icon) is None  # still the cached failure
    images.clear()
    assert images.image(icon) is not None


# -- Menu ---------------------------------------------------------------------


def test_menu_checks_its_lines_as_the_config_loads():
    from macintile.popup import Item, Separator, Submenu

    widget.Menu("Start", entries=[Item("a"), Separator()])
    widget.Menu("Start", entries=lambda: [])  # made as it opens
    with pytest.raises(ValueError, match="Menu: entries must be a list"):
        widget.Menu("Start", entries=cast(Any, "Item"))
    with pytest.raises(ValueError, match="Menu: entries: a line must be"):
        widget.Menu("Start", entries=cast(Any, ["Terminal"]))
    with pytest.raises(ValueError, match="'Programs': a line must be"):
        widget.Menu(
            "Start",
            entries=[Submenu("Programs", cast(Any, [Item("a"), 5]))],
        )
    with pytest.raises(ValueError, match="Menu"):
        widget.Menu(cast(Any, 5))


def test_menu_opens_its_lines_in_its_style_on_a_left_click():
    from macintile.popup import Item

    wm = SettingsWM()
    c = cast(Context, SimpleNamespace(wm=wm))
    lines = [Item("Terminal")]
    m = widget.Menu([Picture("/flag.png", size=20), " Start"], entries=lines)
    assert m.pieces(c) == [pic("/flag.png", 20.0), Piece(" Start")]
    m.click(c, None, 3)
    m.click(c, None, 1)
    assert wm.shown == [lines] and wm.styles == [None]


def test_lazy_commands_in_a_menu_run_on_the_window_manager():
    from macintile.lazy import lazy
    from macintile.popup import Item, Submenu, bind, contents

    ran = []
    wm = SimpleNamespace(
        spawn=lambda cmd: ran.append(cmd),
        after_command=lambda: ran.append("after"),
    )
    lines = bind(
        [
            Item("Terminal", lazy.spawn("open -a Terminal")),
            Item("Finder", lazy.spawn("open ~")),
            Item("plain", lambda: ran.append("plain")),
            Submenu("More", lambda: [Item("Safari", lazy.spawn("safari"))]),
        ],
        wm,
    )
    terminal, finder, plain, more = lines
    assert isinstance(terminal, Item) and terminal.action is not None
    terminal.action()  # its own command, not the last line's
    assert isinstance(finder, Item) and finder.action is not None
    finder.action()
    assert isinstance(plain, Item) and plain.action is not None
    plain.action()
    assert isinstance(more, Submenu)
    (safari,) = contents(more.entries)  # bound as the submenu opens
    assert isinstance(safari, Item) and safari.action is not None
    safari.action()
    # a lazy command relayouts and redraws after, as from a key; a plain
    # function is left as it is
    assert ran == [
        "open -a Terminal",
        "after",
        "open ~",
        "after",
        "plain",
        "safari",
        "after",
    ]


def test_show_popup_takes_a_function_and_binds_its_lines(monkeypatch):
    from macintile.core import manager
    from macintile.lazy import lazy
    from macintile.popup import Item

    shown = []
    monkeypatch.setattr(
        manager.native_popup, "show", lambda lines, *_: shown.append(lines)
    )
    ran = []
    wm = SimpleNamespace(
        click_anchor=None,
        click_owner=None,
        _pressed=None,
        spawn=ran.append,
        after_command=lambda: ran.append("after"),
    )
    manager.WindowManager.show_popup(
        cast(Any, wm), lambda: [Item("Terminal", lazy.spawn("term"))]
    )
    ((terminal,),) = shown
    terminal.action()
    assert ran == ["term", "after"]


def test_control_center_can_show_an_icon():
    picture = widget.Symbol("switch.2", color="#000000", size=16)
    (piece,) = widget.ControlCenter(picture).pieces(cast(Any, None))
    assert piece.image is not None and piece.image.value == "switch.2"
    (piece,) = widget.ControlCenter().pieces(cast(Any, None))
    assert piece.text == "\u2630"


def popup_wm(monkeypatch):
    """A window manager with what `show_popup` needs, and what it showed."""
    from macintile.core import manager

    native, drawn = [], []
    clear = Rect(0, 0, 1440, 830)
    for module, shown in (
        (manager.native_popup, native),
        (manager.popuppanel, drawn),
    ):
        monkeypatch.setattr(
            module, "show", lambda *args, shown=shown: shown.append(args)
        )
        monkeypatch.setattr(module, "close", lambda: None)
    monkeypatch.setattr(manager.popuppanel, "screen_at", lambda x, y: clear)
    screen = SimpleNamespace(
        frame=Rect(0, 0, 1440, 900), rect=Rect(0, 30, 1440, 800)
    )
    wm = SimpleNamespace(
        click_anchor=None,
        click_owner=None,
        _pressed=None,
        current_screen=screen,
    )
    return cast(Any, wm), native, drawn, (screen.frame, screen.rect, clear)


def test_show_popup_where_it_is_told(monkeypatch, caplog):
    from macintile.core.manager import WindowManager
    from macintile.popupstyle import TerminalStyle
    from macintile.popupstyle.base import Spot

    wm, native, drawn, (whole, usable, clear) = popup_wm(monkeypatch)
    show = WindowManager.show_popup

    def spot(at, margin=10.0):
        return Spot(at, whole, usable, margin, clear)

    show(wm, [], at="center")
    show(wm, [], at="top_right", margin=25)
    assert [a[2] for a in native] == [spot("center"), spot("top_right", 25)]
    show(wm, [], TerminalStyle(), at=(200, 100))
    assert drawn[0][4] == spot((200, 100))
    native.clear()
    show(wm, [])
    show(wm, [], at="centre")  # logged, and at the pointer
    show(wm, [], at="top_right", margin=-1)
    assert [a[2] for a in native] == [None, None, None]
    assert "centre" in caplog.text and "margin" in caplog.text


def test_a_popup_knows_the_key_that_opened_it(monkeypatch):
    from macintile.config import Key
    from macintile.core.manager import WindowManager
    from macintile.popupstyle import TerminalStyle

    wm, native, drawn, _ = popup_wm(monkeypatch)
    group = SimpleNamespace(layout=SimpleNamespace(current_window=None))
    wm.current_group = group
    wm.sync_focus = lambda follow: None
    wm.after_command = lambda: None
    show = WindowManager.show_popup
    key = Key(
        ["mod1"],
        "slash",
        lambda wm: show(wm, []),
        lambda wm: show(wm, [], TerminalStyle()),
    )
    WindowManager.run_key(wm, key)
    assert native[0][3] is key and drawn[0][3] is key
    assert wm._pressed is None  # only while its commands run
    wm.click_owner = "a widget"
    WindowManager.run_key(wm, key)
    assert native[1][3] == "a widget"
