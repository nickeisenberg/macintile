"""Windows and focus across screens: a window dragged onto another screen
joins the group shown there; a click on a screen's desktop makes it
current."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from macintile.bar.manager import BarManager
from macintile.config import Group as GroupSpec
from macintile.core import manager
from macintile.core.manager import WindowManager
from macintile.geometry import Rect
from macintile.group import Group
from macintile.layout import Columns
from macintile.native import desktop
from macintile.screen import Screen


class AX:
    def __init__(self, frame):
        self._frame = frame

    def frame(self):
        return self._frame

    def set_frame(self, r):
        self._frame = r

    def move(self, x, y):
        self._frame = Rect(x, y, self._frame.w, self._frame.h)


class Win:
    def __init__(self, frame):
        self.group, self.hidden, self.ax = None, False, AX(frame)

    def __repr__(self):
        return "<Win>"


class WM(WindowManager):
    """The window manager's state without the OS: placements recorded."""

    def __init__(self):
        self.placed = {}
        self.hidden_on = {}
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
        self._focused = None
        self._border = None  # no OS: nothing to draw
        self._bars = BarManager(self)  # none configured: draws nothing
        self._current_screen = 0
        self._sticky_screen = None
        self._desktop_click = None
        self._user_moved = False
        self._saved = {}
        self._gone = {}
        self.groups_map = {g.name: g for g in self.groups}
        self.config = SimpleNamespace(float_rules=[])

    def hide_window(self, win, screen, force=False):
        self.hidden_on[win] = screen
        win.hidden = True

    def place_window(self, win, rect):
        self.placed[win] = rect
        cast(Any, win.ax)._frame = rect
        win.hidden = False
        return False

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


def test_floating_windows_go_with_their_group_when_screens_swap():
    wm = WM()
    one, two = wm.groups
    big, laptop = wm.screens
    tiled = Win(Rect(0, -1080, 1920, 1080))
    calc = Win(Rect(1520, -1080, 400, 300))  # big screen's top-right
    other = Win(Rect(0, 0, 1728, 1117))
    note = Win(Rect(0, 817, 300, 300))  # laptop's bottom-left
    wm.manage(one, tiled)
    wm.manage(one, calc, floating=True)
    wm.manage(two, other)
    wm.manage(two, note, floating=True)

    wm.show_group(one, laptop, focus=False)  # the screens trade groups
    wm.adopt_moved_windows()

    assert laptop.group is one and big.group is two
    assert calc.group is one and calc in one.floating
    assert note.group is two and note in two.floating
    # the same corner of the other screen, size kept
    assert calc.ax.frame() == Rect(1328, 0, 400, 300)
    assert note.ax.frame() == Rect(0, -300, 300, 300)
    assert tiled.group is one and other.group is two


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


def test_reload_keeps_windows_in_their_groups_by_name():
    wm = WM()
    one, two = wm.groups
    three = Group(wm, GroupSpec("3"), [Columns()])  # hidden
    wm.groups.append(three)
    tiled: Any = Win(Rect(0, -1080, 1920, 1080))
    floating: Any = Win(Rect(100, 100, 600, 400))
    parked: Any = Win(Rect(1727, 1116, 800, 600))
    parked.hidden = True
    wm.manage(one, tiled)
    wm.manage(two, floating, floating=True)
    wm.manage(three, parked)

    # the new config drops group 3
    new = [Group(wm, GroupSpec(n), [Columns()]) for n in ("1", "2", "4")]
    wm.replace_groups(new)

    one2, two2, four = new
    assert wm.groups is new and wm.groups_map["4"] is four
    assert [s.group for s in wm.screens] == [one2, two2]
    assert tiled.group is one2 and tiled in one2.layout.get_windows()
    assert floating.group is two2 and floating in two2.floating
    # group 3 is gone: its window joins the group on its home screen (0)
    assert parked.group is one2 and not parked.hidden
    assert wm.placed[tiled] != wm.placed[parked]  # both tiled on screen 0


def test_reload_renamed_shown_group():
    wm = WM()
    one, _ = wm.groups
    win: Any = Win(Rect(0, -1080, 1920, 1080))
    wm.manage(one, win)

    # group 1 is gone; screen 0 shows the first free group, "5"
    new = [Group(wm, GroupSpec(n), [Columns()]) for n in ("5", "2", "6")]
    wm.replace_groups(new)

    assert wm.screens[0].group is new[0]
    assert win.group is new[0]  # joins the group now on its screen
    assert win not in wm.hidden_on


class Exited(Exception):
    """In place of a process that is replaced, or exits."""


def restartable(tmp_path, monkeypatch, config):
    """A WM with ``config`` as its config file, and what it does to
    restart: (stopped, executed, notified)."""
    path = tmp_path / "config.py"
    path.write_text(config)
    wm = WM()
    cast(Any, wm).config = SimpleNamespace(path=path, float_rules=[])
    stopped, executed, notified = [], [], []

    def execve(*args):
        executed.append(args)
        raise Exited

    monkeypatch.setattr(wm, "stop", lambda: stopped.append(True))
    monkeypatch.setattr(manager.os, "execve", execve)
    monkeypatch.setattr(manager, "notify", lambda *a: notified.append(a))
    return wm, stopped, executed, notified


BROKEN = [
    "groups = [",
    "from macintile import widget\nwidget.Clock(update_interval='1')",
    "keys = 5",  # not a ConfigError
]


@pytest.mark.parametrize("config", BROKEN)
def test_restart_with_a_broken_config_keeps_running(
    tmp_path, monkeypatch, config
):
    wm, stopped, executed, notified = restartable(
        tmp_path, monkeypatch, config
    )
    wm.restart()
    assert not stopped and not executed
    assert [title for title, _ in notified] == ["Not restarted: broken config"]


@pytest.mark.parametrize("config", BROKEN)
def test_reload_of_a_broken_config_keeps_the_old_one_and_says_so(
    tmp_path, monkeypatch, config
):
    wm, _, _, notified = restartable(tmp_path, monkeypatch, config)
    old, groups = wm.config, wm.groups
    wm.reload_config()
    assert wm.config is old and wm.groups is groups
    assert [title for title, _ in notified] == ["Config not reloaded"]


def test_restart_with_a_good_config(tmp_path, monkeypatch):
    wm, stopped, executed, notified = restartable(tmp_path, monkeypatch, "")
    with pytest.raises(Exited):
        wm.restart()
    assert stopped and len(executed) == 1 and not notified
    assert "MACINTILE_SHOWN" in executed[0][2]


def test_a_restart_that_fails_exits_for_launchd_to_start_anew(
    tmp_path, monkeypatch
):
    wm, stopped, _, _ = restartable(tmp_path, monkeypatch, "")

    def no_python(*args):
        raise OSError("gone")

    def exit_(code):
        raise Exited(code)

    monkeypatch.setattr(manager.os, "execve", no_python)
    monkeypatch.setattr(manager.os, "_exit", exit_)
    monkeypatch.setattr(manager.logging, "shutdown", lambda: None)
    with pytest.raises(Exited, match="1"):
        wm.restart()
    assert stopped


def test_reload_keeps_hidden_groups_hidden():
    wm = WM()
    three = Group(wm, GroupSpec("3"), [Columns()])
    wm.groups.append(three)
    win: Any = Win(Rect(1727, 1116, 800, 600))
    win.hidden = True
    wm.manage(three, win)

    new = [Group(wm, GroupSpec(n), [Columns()]) for n in ("1", "2", "3")]
    wm.replace_groups(new)

    assert win.group is new[2] and new[2].screen is None
    assert wm.hidden_on[win] is wm.screens[0]
    assert win not in wm.placed


class AppAX(AX):
    """An AX window of an app, as ``Match`` reads it."""

    def __init__(self, app, frame=None, title=""):
        super().__init__(frame or Rect(0, 0, 800, 600))
        self.app_name, self.bundle_id, self.title = app, None, title
        self.key = (app, title)


def test_matched_windows_open_in_their_group():
    from macintile.config import Match

    wm = WM()
    _, laptop = wm.groups
    hidden = Group(wm, GroupSpec("9", matches=[Match(app="Slack")]), [])
    wm.groups.append(hidden)
    wm._current_screen = 1  # the laptop's group is current

    slack = wm._manage(cast(Any, AppAX("Slack")), "tile", False)
    other = wm._manage(cast(Any, AppAX("Terminal")), "tile", False)

    assert slack is hidden and other is laptop
    # group 9 is not shown: its new window is parked at once
    (win,) = hidden.windows
    assert win.hidden and wm.hidden_on[win] is wm.screens[0]


def test_matches_win_over_the_screen_at_startup():
    from macintile.config import Match

    wm = WM()
    big, _ = wm.groups
    big.matches = [Match(app="Mail")]
    on_laptop = Rect(100, 100, 800, 600)

    group = wm._manage(cast(Any, AppAX("Mail", on_laptop)), "tile", True)

    assert group is big


def _floating_layout(group):
    from macintile.layout import Floating

    group.layouts.append(Floating())
    group.set_layout(len(group.layouts) - 1)


def test_a_new_window_in_a_floating_layout_opens_on_its_groups_screen():
    wm = WM()
    big, laptop = wm.groups
    _floating_layout(big)
    wm._current_screen = 0  # big's empty group is current
    ax = AppAX("Terminal", Rect(100, 100, 800, 600))  # but on the laptop

    assert wm._manage(cast(Any, ax), "tile", False) is big
    assert ax.frame() == wm.screens[0].rect.centered_size(800, 600)

    wm.adopt_moved_windows()  # stays in its group
    assert len(big.windows) == 1 and not laptop.windows


def test_a_new_floating_window_opens_on_its_matched_groups_screen():
    from macintile.config import Match

    wm = WM()
    big, laptop = wm.groups
    laptop.matches = [Match(app="Calculator")]
    ax = AppAX("Calculator", Rect(100, -900, 300, 400))  # on the big one

    assert wm._manage(cast(Any, ax), "float", False) is laptop
    assert ax.frame() == wm.screens[1].rect.centered_size(300, 400)

    wm.adopt_moved_windows()
    assert len(laptop.windows) == 1 and not big.windows


def test_a_new_window_on_its_groups_screen_stays_where_it_opened():
    wm = WM()
    big, _ = wm.groups
    _floating_layout(big)
    for kind in ("tile", "float"):
        opened = Rect(37, -1000, 640, 480)
        ax = AppAX(kind, opened)
        wm._manage(cast(Any, ax), cast(Any, kind), False)
        assert ax.frame() == opened


def test_restart_puts_windows_back_in_their_groups(tmp_path, monkeypatch):
    from macintile import paths
    from macintile.config import Match
    from macintile.core import state as saved_groups

    monkeypatch.setattr(
        paths, "saved_groups_file", lambda: tmp_path / "groups.json"
    )

    def ax(pid, wid, app="App"):
        a = AppAX(app)
        a.key = (pid, wid)
        return cast(Any, a)

    # the macintile quitting
    old = WM()
    hidden = Group(old, GroupSpec("9"), [Columns()])
    old.groups.append(hidden)
    old.groups_map = {g.name: g for g in old.groups}
    old._manage(ax(10, 1), "tile", False)  # current group: "1"
    old._current_screen = 1
    old._manage(ax(10, 2), "float", False)  # "2", floating
    hidden.matches = [Match(app="Mail")]
    old._manage(ax(11, 3, "Mail"), "tile", False)  # "9", hidden
    old._manage(cast(Any, AppAX("NoId")), "tile", False)  # no window id
    old.save_groups()

    # the next one: windows come back in a different order and on other
    # screens; each goes back to its group, floating as it was
    new = WM()
    new.groups.append(Group(new, GroupSpec("9"), [Columns()]))
    new.groups_map = {g.name: g for g in new.groups}
    new._saved = saved_groups.load(paths.saved_groups_file())
    assert not paths.saved_groups_file().exists()  # used once
    new._current_screen = 1
    g3 = new._manage(ax(11, 3, "Mail"), "tile", True)
    g2 = new._manage(ax(10, 2), "tile", True)
    g1 = new._manage(ax(10, 1), "tile", True)
    unknown = new._manage(ax(10, 99), "tile", False)
    assert [g.name for g in (g1, g2, g3)] == ["1", "2", "9"]
    assert new.windows[(10, 2)] in g2.floating
    assert new.windows[(11, 3)].hidden  # group 9 isn't shown
    assert unknown.name == "2"  # not saved: the current group
    assert new._saved == {}


class ParkingWM(WM):
    """Parks hidden windows off every screen, as macOS sees them."""

    def hide_window(self, win, screen, force=False):
        if not win.hidden:
            win.saved_rect = win.ax.frame()
        win.ax.set_frame(Rect(5000, 5000, 800, 600))
        super().hide_window(win, screen, force)


def test_a_floating_window_of_a_hidden_group_stays_hidden_at_startup():
    wm = ParkingWM()
    wm.groups.append(Group(wm, GroupSpec("9"), [Columns()]))
    wm.groups_map = {g.name: g for g in wm.groups}
    # restarted: the window was floating in group 9, which isn't shown
    from macintile.core.state import Saved

    wm._saved = {"10:7": Saved("9", True)}
    a: Any = AppAX("App", Rect(100, 100, 800, 600))  # on the laptop
    a.key = (10, 7)
    group = wm._manage(cast(Any, a), "float", True)

    (win,) = group.windows
    assert group.name == "9" and win in group.floating
    # parked, not brought onto the current screen over group 1
    assert win.hidden and a.frame() == Rect(5000, 5000, 800, 600)
    assert win.saved_rect == Rect(100, 100, 800, 600)  # back there later


def test_a_floating_window_left_parked_comes_back_to_its_hidden_group():
    wm = ParkingWM()
    wm.groups.append(Group(wm, GroupSpec("9"), [Columns()]))
    wm.groups_map = {g.name: g for g in wm.groups}
    from macintile.config import Match

    wm.groups[2].matches = [Match(app="App")]
    a = AppAX("App", Rect(9000, 9000, 800, 600))  # a crash left it there
    group = wm._manage(cast(Any, a), "float", True)

    (win,) = group.windows
    assert group.name == "9" and win.hidden
    # it comes back on screen when group 9 is shown
    assert win.saved_rect is not None
    assert any(
        s.rect.contains_point(*win.saved_rect.center) for s in wm.screens
    )


def _parked_float_in_unpinned_group(saved):
    """Group 3 (no screen_affinity), hidden, with a floating window that
    was at ``saved`` before it was parked."""
    wm = ParkingWM()
    three = Group(wm, GroupSpec("3"), [Columns()])
    wm.groups.append(three)
    term: Any = Win(Rect(5000, 5000, 400, 300))
    wm.manage(three, term, floating=True)
    term.hidden, term.saved_rect = True, saved
    return wm, three, term


def test_a_floating_window_shown_on_another_screen_keeps_size_and_spot():
    # parked from the laptop's bottom-right corner
    wm, three, term = _parked_float_in_unpinned_group(
        Rect(1328, 817, 400, 300)
    )

    wm.show_group(three, wm.screens[0], focus=False)  # on the big one

    assert not term.hidden
    assert term.ax.frame() == Rect(1520, -300, 400, 300)  # its corner


def test_a_floating_window_whose_display_is_gone_is_centred_size_kept():
    wm, three, term = _parked_float_in_unpinned_group(
        Rect(3000, 100, 400, 300)  # on no screen now
    )

    wm.show_group(three, wm.screens[0], focus=False)

    assert term.ax.frame() == Rect(760, -690, 400, 300)


def test_quitting_puts_parked_windows_back_where_they_were():
    wm, _, term = _parked_float_in_unpinned_group(Rect(100, 100, 400, 300))
    wm._stopped, wm._hotkeys = False, None
    wm.apps = cast(Any, SimpleNamespace(stop=lambda: None))
    cast(Any, wm).save_groups = lambda: None

    wm.stop()

    # on the laptop, where it was, not on group 3's home (the big screen)
    assert not term.hidden
    assert term.ax.frame() == Rect(100, 100, 400, 300)


def test_saved_groups_file_missing_or_broken(tmp_path):
    from macintile.core import state as saved_groups

    path = tmp_path / "groups.json"
    assert saved_groups.load(path) == {}
    path.write_text("{not json")
    assert saved_groups.load(path) == {}
    assert not path.exists()
    path.write_text('{"1:2": {"group": "3"}}')  # no "floating"
    assert saved_groups.load(path) == {}
    saved_groups.save(path, {"1:2": saved_groups.Saved("3", True)})
    assert saved_groups.load(path) == {"1:2": saved_groups.Saved("3", True)}
    assert saved_groups.key_of((1, 2)) == "1:2"
    assert saved_groups.key_of(("el", object())) is None


def _empty_group_focus(monkeypatch, click):
    """Switch the laptop to an empty group; what took focus."""
    took: list[str] = []
    monkeypatch.setattr(
        desktop, "focus", lambda frame, wanted=None: took.append("click")
    )
    monkeypatch.setattr(
        "macintile.core.manager.skylight.focus_self",
        lambda: took.append("self"),
    )
    wm = WM()
    wm.config = SimpleNamespace(
        float_rules=[], click_desktop_on_empty_group=click
    )
    wm.focus_group(wm.groups[1])  # nothing in it
    assert wm.focused is None and wm._current_screen == 1
    return took


def test_empty_group_takes_the_keyboard_by_default(monkeypatch):
    # the last app stays in front, as on an empty macOS Space
    assert _empty_group_focus(monkeypatch, False) == ["self"]


def test_empty_group_can_click_its_desktop(monkeypatch):
    # Finder takes focus there
    assert _empty_group_focus(monkeypatch, True) == ["click"]


# -- focus on an empty screen ------------------------------------------------


def _fake_desktop(monkeypatch, covered):
    """``covered``: whether a window covers the centre, one look after
    another (the last one from then on). Returns the calls made and the
    pending retries."""
    answers = list(covered)
    calls: list[str] = []
    later: list = []

    def covering(x, y):
        covered = answers.pop(0) if len(answers) > 1 else answers[0]
        return ["Alacritty"] if covered else []

    monkeypatch.setattr(desktop, "_covering", covering)
    monkeypatch.setattr(desktop, "_click", lambda x, y: calls.append("click"))
    monkeypatch.setattr(
        desktop.skylight, "focus_self", lambda: calls.append("self")
    )
    monkeypatch.setattr(
        desktop.runloop,
        "call_later",
        lambda delay, fn, *args: later.append((fn, args)),
    )
    return calls, later


def _run(later):
    while later:
        fn, args = later.pop(0)
        fn(*args)


def test_empty_screen_focus_clicks_the_desktop(monkeypatch):
    calls, later = _fake_desktop(monkeypatch, [False])
    desktop.focus(Rect(0, 0, 100, 100))
    assert calls == ["click"] and not later


def test_empty_screen_focus_waits_for_hidden_windows_to_go(monkeypatch):
    # the group just hidden still shows there for a moment
    calls, later = _fake_desktop(monkeypatch, [True, True, False])
    desktop.focus(Rect(0, 0, 100, 100))
    assert calls == ["self"]  # keystrokes off the old window at once
    _run(later)
    assert calls == ["self", "click"]  # Finder takes focus there


def test_empty_screen_focus_gives_up_on_a_window_that_stays(monkeypatch):
    calls, later = _fake_desktop(monkeypatch, [True])
    desktop.focus(Rect(0, 0, 100, 100))
    _run(later)
    assert calls == ["self"]


def test_a_newer_focus_cancels_the_retries(monkeypatch):
    calls, later = _fake_desktop(monkeypatch, [True, False])
    desktop.focus(Rect(0, 0, 100, 100))
    pending = list(later)
    later.clear()
    desktop.focus(Rect(200, 0, 100, 100))  # focus moved on: clear there
    assert calls == ["self", "click"]
    _run(pending)
    assert calls == ["self", "click"]  # no late click on the first screen


def test_a_pending_desktop_click_is_dropped_once_focus_moves_on(monkeypatch):
    calls, later = _fake_desktop(monkeypatch, [True, False])
    still = [True]
    desktop.focus(Rect(0, 0, 100, 100), lambda: still[0])
    assert calls == ["self"]
    still[0] = False  # a window took focus before the centre cleared
    _run(later)
    assert calls == ["self"]  # no late click


def test_the_empty_group_still_wants_the_desktop_until_focus_moves():
    wm = WM()
    laptop = wm.groups[1]  # on screen 1, empty
    wm._current_screen = 1
    screen = wm.screens[1]
    assert wm._desktop_wanted(screen)  # its group is empty, nothing focused
    wm._current_screen = 0  # focus went to the other screen
    assert not wm._desktop_wanted(screen)
    wm._current_screen = 1
    win = Win(Rect(0, 0, 800, 600))
    wm.manage(laptop, win)  # a window opened in the group
    assert not wm._desktop_wanted(screen)


def test_unplugging_a_display_forgets_its_screen_index():
    import time

    wm = WM()
    wm._current_screen = 1
    wm._sticky_screen = 1  # an empty group on the laptop had focus
    wm._desktop_click = (time.monotonic(), 1)  # just clicked there
    only = Rect(0, 0, 1920, 1080)
    cast(Any, wm)._screen_geometry = lambda: [(only, only, None)]

    wm._setup_screens()  # the laptop's display is gone

    assert len(wm.screens) == 1 and wm.current_screen is wm.screens[0]
    assert wm._sticky_screen is None and wm._desktop_click is None
    assert not wm._held_by_desktop_click(None)  # no IndexError later


def test_a_floating_window_sent_to_the_other_screens_group_goes_there():
    wm = WM()
    big, laptop = wm.groups
    cast(Any, wm).focus_group = lambda group: None
    cast(Any, wm).focus_window = lambda win: None
    wm.groups_map = {g.name: g for g in wm.groups}
    win = Win(Rect(100, -900, 600, 400))  # on the big display
    wm.manage(big, win, floating=True)

    wm.move_window_to_group(cast(Any, win), "2")

    assert win.group is laptop and win in laptop.floating
    frame = win.ax.frame()
    assert (frame.w, frame.h) == (600, 400)  # its size kept
    assert wm.screens[1].rect.contains_point(*frame.center)
    wm.adopt_moved_windows()  # the next settle doesn't take it back
    assert win.group is laptop


def test_a_tiled_window_sent_to_a_floating_layout_on_the_other_screen():
    wm = WM()
    big, laptop = wm.groups
    cast(Any, wm).focus_group = lambda group: None
    cast(Any, wm).focus_window = lambda win: None
    wm.groups_map = {g.name: g for g in wm.groups}
    _floating_layout(laptop)
    win = Win(Rect(0, -1080, 1920, 1080))  # fills the big display
    wm.manage(big, win)

    wm.move_window_to_group(cast(Any, win), "2")

    # centred there, cut to fit; not marked floating: a layout that tiles
    # would place it
    assert win.group is laptop and win not in laptop.floating
    assert win.ax.frame() == Rect(0, 18, 1728, 1080).rounded()
    wm.adopt_moved_windows()
    assert win.group is laptop


def test_windows_in_a_floating_layout_go_with_their_group():
    wm = WM()
    one, laptop = wm.groups[0], wm.screens[1]
    _floating_layout(one)
    win = Win(Rect(1520, -1080, 400, 300))  # big screen's top-right
    wm.manage(one, win)

    wm.show_group(one, laptop, focus=False)  # the screens trade groups
    wm.adopt_moved_windows()

    assert win.group is one and win.ax.frame() == Rect(1328, 0, 400, 300)


def test_showing_a_group_of_floating_windows_focuses_the_newest():
    wm = WM()
    one, _ = wm.groups
    two = Group(wm, GroupSpec("3"), [Columns()])
    wm.groups.append(two)
    focused, emptied = [], []
    cast(Any, wm).focus_window = focused.append
    cast(Any, wm)._focus_desktop = emptied.append
    settings = Win(Rect(100, -900, 600, 400))
    calc = Win(Rect(200, -800, 300, 400))
    wm.manage(one, settings, calc, floating=True)  # never focused

    wm.focus_group(one)
    assert focused == [calc] and emptied == []

    one.focus(settings)  # the last focused one comes first
    wm.focus_group(one)
    assert focused == [calc, settings]

    wm.focus_group(two)  # really empty
    assert len(focused) == 2 and len(emptied) == 1


def _restart_wm(monkeypatch):
    """A WM with groups 1 to 4, 1 and 2 shown, and what it focuses."""
    wm = WM()
    wm.groups += [Group(wm, GroupSpec(n), [Columns()]) for n in "34"]
    wm.groups_map = {g.name: g for g in wm.groups}
    focused: list[Any] = []
    cast(Any, wm).focus_window = focused.append
    cast(Any, wm)._focus_desktop = lambda screen: focused.append(None)
    return wm, focused


def _handed_on(monkeypatch, wm):
    """What a restart of ``wm`` hands to the next macintile."""
    from macintile.core import state

    for name, value in wm._shown().env().items():
        monkeypatch.setenv(name, value)
    shown = state.take_shown()
    assert shown is not None
    assert state.take_shown() is None  # taken: not for the next start
    return shown


def test_a_restart_comes_back_to_the_groups_and_window(monkeypatch):
    def windows(wm):
        for n in (1, 2):
            ax: Any = AppAX("App")
            ax.key = (10, n)
            win = Win(Rect(0, 0, 800, 600))
            win.ax = ax
            wm.manage(wm.groups_map["4"], win)
            yield win

    old, _ = _restart_wm(monkeypatch)
    old.show_group(old.groups_map["3"], old.screens[0])
    old.show_group(old.groups_map["4"], old.screens[1])
    first, _second = windows(old)
    old._focused = cast(Any, first)
    shown = _handed_on(monkeypatch, old)
    assert shown.groups == ["3", "4"] and shown.current == 1

    new, focused = _restart_wm(monkeypatch)
    new._show_again(shown)
    assert [s.group.name for s in new.screens if s.group] == ["3", "4"]
    assert new.groups_map["1"].screen is None
    assert new._current_screen == 1
    first, second = windows(new)
    new._focus_again(shown)
    assert focused == [first]

    new.groups_map["4"].remove(first)  # gone meanwhile: the group's
    new._focus_again(shown)
    assert focused == [first, second]


def test_a_restart_into_other_groups_or_displays(monkeypatch):
    from macintile.core import state

    wm, focused = _restart_wm(monkeypatch)
    wm._show_again(state.Shown(["3"], 0, None))  # a display was added
    assert [s.group.name for s in wm.screens if s.group] == ["1", "2"]
    # group 9 is no longer in the config, and there is no screen 7
    wm._show_again(state.Shown(["9", "4"], 7, None))
    assert [s.group.name for s in wm.screens if s.group] == ["1", "4"]
    assert wm._current_screen == 0
    wm._focus_again(state.Shown(["9", "4"], 7, None))
    assert focused == [None]  # an empty group: its desktop


def test_a_fresh_start_or_a_broken_hand_on_shows_nothing_again(monkeypatch):
    from macintile.core import state

    monkeypatch.delenv(state.SHOWN_ENV, raising=False)
    assert state.take_shown() is None
    for text in ("{", "[]", "5", "{}"):
        monkeypatch.setenv(state.SHOWN_ENV, text)
        assert state.take_shown() is None


def _displays(wm, *rects):
    cast(Any, wm)._screen_geometry = lambda: [(r, r, {}) for r in rects]


def _shown_groups(wm):
    return [s.group.name if s.group else None for s in wm.screens]


def _displays_wm():
    """Groups 1 to 4, 1 and 2 pinned to the big display, 3 and 4 to the
    laptop's; 2 and 4 shown."""
    wm = WM()
    wm.groups = [
        Group(wm, GroupSpec(n, screen_affinity=a), [Columns()])
        for n, a in (("1", 0), ("2", 0), ("3", 1), ("4", 1))
    ]
    wm.groups_map = {g.name: g for g in wm.groups}
    cast(Any, wm)._bars = SimpleNamespace(sync=lambda: None)
    cast(Any, wm)._set_wallpapers = lambda: None
    big, laptop = (s.rect for s in wm.screens)
    _displays(wm, big, laptop)
    wm._setup_screens()
    for name, screen in (("2", 0), ("4", 1)):
        wm.show_group(wm.groups_map[name], wm.screens[screen], focus=False)
    return wm, big, laptop


def test_a_display_that_comes_back_shows_its_group_again():
    wm, big, laptop = _displays_wm()
    _displays(wm, big)  # unplugged
    wm._on_screens_changed()
    assert _shown_groups(wm) == ["2"]
    _displays(wm, big, laptop)
    wm._on_screens_changed()
    assert _shown_groups(wm) == ["2", "4"]

    _displays(wm, big)
    wm._on_screens_changed()
    wm.show_group(wm.groups_map["4"], wm.screens[0], focus=False)
    _displays(wm, big, laptop)  # it goes back to its display
    wm._on_screens_changed()
    assert _shown_groups(wm) == ["1", "4"]


def test_no_displays_for_a_moment_keeps_the_screens():
    wm, big, laptop = _displays_wm()
    screens = wm.screens
    _displays(wm)
    wm._on_screens_changed()
    assert wm.screens is screens and _shown_groups(wm) == ["2", "4"]
    _displays(wm, big, laptop)
    wm._on_screens_changed()
    assert _shown_groups(wm) == ["2", "4"]


def test_hidden_windows_of_shown_groups_are_parked_again():
    wm, big, laptop = _displays_wm()
    shown, stacked, hidden = Win(laptop), Win(laptop), Win(laptop)
    four, three = wm.groups_map["4"], wm.groups_map["3"]
    wm.manage(four, shown, stacked)
    wm.manage(three, hidden)
    stacked.hidden, hidden.hidden = True, True
    parked = []
    cast(Any, wm).hide_window = lambda win, screen, force=False: parked.append(
        (win, screen.index, force)
    )
    cast(Any, wm).relayout = lambda: None

    _displays(wm, big, Rect(0, 0, 2560, 1440))  # a bigger laptop display
    wm._on_screens_changed()

    assert (stacked, 1, True) in parked and (hidden, 1, True) in parked
    assert not [p for p in parked if p[0] is shown]
    parked.clear()
    _displays(wm, big)  # the same on a reload that finds fewer
    wm._update_screen_geometry()
    assert {p[0] for p in parked} == {shown, stacked, hidden}
