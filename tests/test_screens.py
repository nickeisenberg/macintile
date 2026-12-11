"""Windows and focus across screens: a window dragged onto another screen
joins the group shown there; a click on a screen's desktop makes it
current."""

from typing import Any, cast

from macintile.config import Group as GroupSpec
from macintile.geometry import Rect
from macintile.group import Group
from macintile.layout import Columns
from macintile.native import desktop
from macintile.screen import Screen
from macintile.wm import WindowManager


class AX:
    def __init__(self, frame):
        self._frame = frame

    def frame(self):
        return self._frame


class Win:
    def __init__(self, frame):
        self.group, self.hidden, self.ax = None, False, AX(frame)

    def __repr__(self):
        return "<Win>"


class WM(WindowManager):
    """The window manager's state without the OS: placements recorded."""

    def __init__(self):
        self.placed = {}
        big = Rect(0, -1080, 1920, 1080)  # the external display, above
        laptop = Rect(0, 0, 1728, 1117)
        self.screens = [
            Screen(self, i, r, r) for i, r in enumerate([big, laptop])
        ]
        self.groups = [
            Group(self, GroupSpec(name), [Columns()]) for name in "12"
        ]
        for screen, group in zip(self.screens, self.groups, strict=True):
            screen.group, group.screen = group, screen
        self.windows = {}
        self.focused = None
        self._current_screen = 0
        self._sticky_screen = None
        self._desktop_click = None
        self._user_moved = False

    def place_window(self, win, rect):
        self.placed[win] = rect
        cast(Any, win.ax)._frame = rect

    def update_status(self):
        pass

    def manage(self, group, *wins, floating=False):
        for w in wins:
            group.add(w, floating=floating)
            cast(Any, self.windows)[len(self.windows)] = w


def test_dragged_window_joins_the_other_screens_group():
    wm = WM()
    big, laptop = wm.groups
    stays = Win(Rect(0, -1080, 960, 1080))
    dragged = Win(Rect(400, 300, 800, 600))  # dropped on the laptop
    wm.manage(big, stays, dragged)

    wm.adopt_moved_windows()

    assert dragged.group is laptop and stays.group is big
    # tiled into the laptop's screen; the other window fills the big one
    assert wm.placed[dragged] == wm.screens[1].rect
    assert wm.placed[stays] == wm.screens[0].rect
    assert wm.focused is dragged and wm._current_screen == 1


def test_floating_stays_floating_and_where_dropped():
    wm = WM()
    big, laptop = wm.groups
    dragged = Win(Rect(400, 300, 800, 600))
    wm.manage(big, dragged, floating=True)

    wm.adopt_moved_windows()

    assert dragged.group is laptop and dragged in laptop.floating
    assert dragged not in wm.placed


def test_windows_on_their_screen_or_hidden_stay():
    wm = WM()
    big, _ = wm.groups
    on_screen = Win(Rect(0, -1080, 960, 1080))
    hidden = Win(Rect(1727, 1116, 800, 600))  # parked in a corner
    hidden.hidden = True
    wm.manage(big, on_screen, hidden)

    wm.adopt_moved_windows()

    assert on_screen.group is big and hidden.group is big
    assert wm.placed == {}


def test_desktop_click_makes_its_screen_current(monkeypatch):
    monkeypatch.setattr(desktop, "window_at", lambda x, y: False)
    wm = WM()
    big, laptop = wm.groups
    on_big: Any = Win(Rect(0, -1080, 1920, 1080))
    wm.manage(big, on_big)
    wm.focused = on_big

    wm._on_click(800, 500)  # the laptop's desktop

    assert wm._current_screen == 1 and wm.focused is None
    assert wm.current_group is laptop
    assert wm._sticky_screen == 1  # its group is empty: keep it
    # macOS then activates Finder, which reports a window on the big one
    assert wm._held_by_desktop_click(on_big)
    assert wm._current_screen == 1


def test_click_on_a_window_lets_focus_follow(monkeypatch):
    wm = WM()
    big, _ = wm.groups
    on_big: Any = Win(Rect(0, -1080, 1920, 1080))
    wm.manage(big, on_big)
    monkeypatch.setattr(desktop, "window_at", lambda x, y: False)
    wm._on_click(800, 500)
    monkeypatch.setattr(desktop, "window_at", lambda x, y: True)

    wm._on_click(500, -500)  # then on the big screen's window

    assert not wm._held_by_desktop_click(on_big)


def test_tiled_window_dragged_on_its_screen_snaps_back():
    wm = WM()
    big, _ = wm.groups
    tiled = Win(Rect(0, -1080, 1920, 1080))
    floating = Win(Rect(100, -900, 600, 400))
    wm.manage(big, tiled)
    wm.manage(big, floating, floating=True)
    tiled.ax._frame = Rect(150, -1000, 1920, 1080)  # nudged, same screen
    floating.ax._frame = Rect(300, -800, 600, 400)  # moved, same screen

    wm.settle_moves()  # our own moves: nothing happens
    assert wm.placed == {}

    wm._user_moved = True  # the user dragged
    wm.settle_moves()
    assert wm.placed[tiled] == wm.screens[0].rect
    assert floating not in wm.placed
    assert not wm._user_moved
