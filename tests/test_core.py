"""Tests for the pure core pulled out of the window manager."""

from macintile.config import Group as GroupSpec
from macintile.config import Match
from macintile.geometry import Rect
from macintile.group import Group
from macintile.layout import Columns
from macintile.rules import classify
from macintile.screen import Screen, affine_screen, assign_groups
from macintile.status import format_status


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
    assert format_status(screens, groups, 0) == "[1] 2 columns  │  (7) columns"
    assert format_status(screens, groups, 1) == "(1) 2 columns  │  [7] columns"
    # each screen names its own group's layout, not the focused one's
    screens[1].group.next_layout()
    other = screens[1].group.layout.name
    assert format_status(screens, groups, 0) == f"[1] 2 columns  │  (7) {other}"
