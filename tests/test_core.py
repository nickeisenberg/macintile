"""Tests for the pure core pulled out of the window manager."""

import pytest

from macintile.config import Group as GroupSpec
from macintile.config import Match, ScreenIndicator
from macintile.geometry import Rect
from macintile.group import Group
from macintile.layout import Columns
from macintile.rules import classify, wants_center
from macintile.screen import Screen, affine_screen, assign_groups
from macintile.status import format_status, screen_status, text_of

BLACK = (0.0, 0.0, 0.0, 1.0)


class AXStub:
    def __init__(self, subrole="AXStandardWindow", **kw):
        self.role = kw.get("role", "AXWindow")
        self.subrole = subrole
        self.minimized = kw.get("minimized", False)
        self.fullscreen = kw.get("fullscreen", False)
        self.resizable = kw.get("resizable", True)
        self.app_name = kw.get("app_name", "App")
        self.bundle_id = None
        self.title = kw.get("title", "")


def test_classify():
    assert classify(AXStub(), []) == "tile"
    assert classify(AXStub(resizable=False), []) == "float"
    assert classify(AXStub("AXDialog"), []) == "float"
    assert classify(AXStub("AXUnknown"), []) is None
    assert classify(AXStub(minimized=True), []) is None
    assert classify(AXStub(role="AXSheet"), []) is None
    rules = [Match(app="Calculator")]
    assert classify(AXStub(app_name="Calculator"), rules) == "float"


def test_wants_center():
    rules = [Match(app="Calculator"), Match(title="powermenu", center=True)]
    assert wants_center(AXStub(title="powermenu"), rules)
    assert not wants_center(AXStub(app_name="Calculator"), rules)
    assert not wants_center(AXStub(title="other"), rules)
    # center is not part of matching
    assert Match(title="x", center=True).compare(AXStub(title="x"))


def test_centered_size():
    assert Rect(100, 50, 1000, 800).centered_size(400, 200) == Rect(
        400, 350, 400, 200
    )


class Win:
    def __init__(self):
        self.group, self.hidden = None, False


def make(n_screens, specs):
    groups = [Group(None, spec, [Columns()]) for spec in specs]
    screens = [
        Screen(None, i, Rect(i * 100, 0, 100, 100), Rect(i * 100, 0, 100, 100))
        for i in range(n_screens)
    ]
    return screens, groups


PINNED = [
    GroupSpec("1", screen_affinity=0),
    GroupSpec("2", screen_affinity=0),
    GroupSpec("7", screen_affinity=1),
]


def test_assign_groups_respects_affinity_and_previous():
    screens, groups = make(2, PINNED)
    assign_groups(screens, groups, [])
    assert [s.group and s.group.name for s in screens] == ["1", "7"]
    assert groups[0].screen is screens[0] and groups[1].screen is None
    # a display goes away: the survivor keeps its group
    one, _ = make(1, [])
    assign_groups(one, groups, [screens[0].group, screens[1].group])
    assert one[0].group is not None and one[0].group.name == "1"
    assert groups[2].screen is None


def test_affine_screen_needs_the_display():
    screens, groups = make(1, PINNED)
    assert affine_screen(groups[2], screens) is None
    assert affine_screen(groups[0], screens) is screens[0]


def test_format_status():
    screens, groups = make(2, PINNED)
    assign_groups(screens, groups, [])
    groups[1].windows.append(Win())  # hidden group "2" with a window
    left = screen_status(screens[0], screens, groups)
    assert text_of(left) == "(1) 2  columns"
    assert [seg.text for seg in left if seg.color == BLACK] == ["2"]
    right = screen_status(screens[1], screens, groups)
    assert text_of(right) == "(7)  columns"
    assert not any(seg.color == BLACK for seg in right)
    assert (
        text_of(format_status(screens, groups))
        == "(1) 2  columns  │  (7)  columns"
    )
    # each screen names its own group's layout
    shown = screens[1].group
    assert shown is not None
    shown.windows.append(Win())
    shown.next_layout()
    other = shown.layout.name
    right = screen_status(screens[1], screens, groups)
    assert text_of(right) == f"(7)  {other}"
    assert [seg.text for seg in right if seg.color == BLACK] == ["(7)"]
    assert text_of(screen_status(screens[0], screens, groups)) == (
        "(1) 2  columns"
    )


def test_screen_indicator_options():
    screens, groups = make(2, PINNED)
    assign_groups(screens, groups, [])
    groups[1].windows.append(Win())  # hidden group "2" with a window

    def text(**options):
        ind = ScreenIndicator(**options)
        return text_of(screen_status(screens[0], screens, groups, ind))

    assert text() == "(1) 2  columns"
    assert text(current="[{}]", separator=" | ") == "[1] | 2  columns"
    assert text(other="<{}>") == "(1) <2>  columns"
    assert text(layout_format=" - {}") == "(1) 2 - columns"
    assert text(show_layout=False) == "(1) 2"
    groups[1].windows.clear()  # "2" is empty now; "1" is shown, so stays
    assert text(hide_empty=True) == "(1)  columns"


def test_screen_indicator_colours():
    screens, groups = make(1, PINNED)
    assign_groups(screens, groups, [])
    groups[1].windows.append(Win())
    ind = ScreenIndicator(
        active="#f00", inactive="#00ff0080", layout_color="#00f"
    )
    segs = screen_status(screens[0], screens, groups, ind)
    by_text = {seg.text.strip(): seg.color for seg in segs if seg.text.strip()}
    assert by_text["2"] == (1.0, 0.0, 0.0, 1.0)
    assert by_text["(1)"] == (0.0, 1.0, 0.0, 128 / 255)
    assert by_text["columns"] == (0.0, 0.0, 1.0, 1.0)


@pytest.mark.parametrize(
    "options",
    [
        {"active": "red"},
        {"inactive": "#12"},
        {"active": None},
        {"layout_color": None},
        {"focused": "{1}"},
        {"focused_color": "orange"},
        {"current": "{0} {1}"},
    ],
)
def test_screen_indicator_rejects_bad_options(options):
    with pytest.raises(ValueError):
        ScreenIndicator(**options)


def test_focused_screen_stands_out():
    screens, groups = make(2, PINNED)
    assign_groups(screens, groups, [])
    left, right = screens

    def texts(on, **options):
        ind = ScreenIndicator(**options)
        return [
            text_of(screen_status(s, screens, groups, ind, on))
            for s in screens
        ]

    assert texts(left) == ["[1] 2  columns", "(7)  columns"]
    assert texts(right) == ["(1) 2  columns", "[7]  columns"]
    assert texts(right, focused="<{}>")[1] == "<7>  columns"
    assert text_of(format_status(screens, groups, focused=left)) == (
        "[1] 2  columns  │  (7)  columns"
    )
    # focused_color: the focused group only
    ind = ScreenIndicator(focused_color="#f00")
    segs = screen_status(left, screens, groups, ind, left)
    assert segs[0] == ("[1]", (1.0, 0.0, 0.0, 1.0))
    assert segs[2].color == ind.inactive


def test_one_screen_needs_no_focus_mark():
    screens, groups = make(1, PINNED)
    assign_groups(screens, groups, [])
    status = screen_status(screens[0], screens, groups, focused=screens[0])
    assert text_of(status).startswith("(1)")
    # but focused_color still colours the group on it
    ind = ScreenIndicator(focused_color="#f00")
    segs = screen_status(screens[0], screens, groups, ind, screens[0])
    assert segs[0] == ("(1)", (1.0, 0.0, 0.0, 1.0))
