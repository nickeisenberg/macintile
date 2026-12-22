from typing import Any, cast

import pytest

from macintile import confreader, keys
from macintile.config import Group as GroupSpec
from macintile.config import Key, Match
from macintile.confreader import ConfigError, build_keymap
from macintile.geometry import Rect, hide_position
from macintile.group import Group
from macintile.layout import Columns
from macintile.lazy import lazy


def test_parse_keys():
    assert keys.parse(["mod1", "control"], "h") == (4, keys.ALT | keys.CONTROL)
    assert keys.parse(["cmd"], "Return") == (36, keys.CMD)
    with pytest.raises(ValueError):
        keys.parse(["hyper"], "h")


def test_build_keymap_reports_bad_keys():
    with pytest.raises(ConfigError):
        build_keymap([Key(["mod1"], "nope")])


def test_hide_position_avoids_neighbour():
    left = Rect(0, 0, 1000, 800)
    right = Rect(1000, 0, 1000, 800)
    # bottom-right would overlap `right` by 1px at the top: go bottom-left
    assert hide_position(left, (400, 300), [right]) == (-399, 799)
    assert hide_position(left, (400, 300), []) == (999, 799)
    below = Rect(0, 800, 2000, 800)
    x, y = hide_position(left, (400, 300), [below])
    assert Rect(x, y, 400, 300).intersection_area(below) == 0


def test_moved_between_keeps_the_spot_on_the_screen():
    src, dest = Rect(0, 0, 1000, 1000), Rect(2000, 0, 500, 500)
    # halfway across the room it has stays halfway
    assert Rect(400, 400, 200, 200).moved_between(src, dest) == Rect(
        2150, 150, 200, 200
    )
    # a corner stays that corner
    assert Rect(800, 0, 200, 200).moved_between(src, dest) == Rect(
        2300, 0, 200, 200
    )
    # partly off its screen: kept inside the new one
    assert Rect(900, -50, 200, 200).moved_between(src, dest) == Rect(
        2300, 0, 200, 200
    )
    # too big for the new screen: cut to fit
    assert Rect(0, 0, 800, 800).moved_between(src, dest) == dest


class FakeAXWindow:
    def __init__(self, app_name, title, bundle_id=None):
        self.app_name, self.title, self.bundle_id = app_name, title, bundle_id


def test_match():
    import re

    calc = FakeAXWindow("Calculator", "x")
    assert Match(app="Calculator").compare(calc)
    assert not Match(app="Calculator", title="y").compare(calc)
    assert Match(title=re.compile("^Pre")).compare(
        FakeAXWindow("A", "Preferences")
    )


def test_match_func_is_anded_not_a_catch_all():
    small = Match(func=lambda w: w.title == "small")
    assert small.compare(FakeAXWindow("A", "small"))
    assert not small.compare(FakeAXWindow("A", "big"))
    assert not Match(app="B", func=lambda w: True).compare(
        FakeAXWindow("A", "x")
    )


def test_a_match_func_that_raises_is_no_match(caplog):
    broken = Match(func=lambda w: w.title.startswith("x"))
    untitled = FakeAXWindow("A", None)  # a window with no title yet
    assert not broken.compare(untitled)
    assert not broken.compare(untitled)
    assert len(caplog.records) == 1  # logged once, not per window
    assert broken.compare(FakeAXWindow("A", "xterm"))
    assert broken == Match(func=broken.func)  # not part of equality


# --- lazy + group against a fake window manager ---------------------------


class FakeWin:
    def __init__(self, name):
        self.name, self.group, self.hidden = name, None, False

    def __repr__(self):
        return self.name


class FakeScreen:
    def __init__(self):
        self.rect = self.frame = Rect(0, 0, 1000, 800)
        self.index = 0


class FakeWM:
    def __init__(self):
        self.placed, self.hid = {}, []
        self.screens = [FakeScreen()]
        self.group = Group(self, GroupSpec("1"), [Columns()])
        self.group.screen = cast(Any, self.screens[0])
        self.calls = []

    def select(self, sel, key):
        return {"layout": self.group.layout, "group": self.group}.get(sel)

    def place_window(self, w, r):
        self.placed[w] = r
        w.hidden = False

    def hide_window(self, w, s, force=False):
        self.hid.append(w)
        w.hidden = True

    def restore_window(self, w, s):
        w.hidden = False

    def raise_window(self, w):
        pass

    def spawn(self, cmd):
        self.calls.append(cmd)


def test_lazy_resolves_layout_and_root():
    wm = FakeWM()
    a, b = FakeWin("a"), FakeWin("b")
    wm.group.add(a)
    wm.group.add(b)
    lazy.layout.left()(wm)
    assert wm.group.layout.current_window is a
    lazy.spawn("x")(wm)
    assert wm.calls == ["x"]
    assert repr(lazy.group["3"].toscreen()) == "lazy.group['3'].toscreen()"


def test_group_layout_and_hide():
    wm = FakeWM()
    a, b = FakeWin("a"), FakeWin("b")
    wm.group.add(a)
    wm.group.add(b)
    wm.group.layout_all()
    assert wm.placed[a] == Rect(0, 0, 500, 800)
    wm.group.hide()
    assert wm.hid == [a, b]


def test_group_floating_and_focus():
    wm = FakeWM()
    a, b = FakeWin("a"), FakeWin("b")
    wm.group.add(a)
    wm.group.add(b, floating=True)
    wm.group.focus(b)
    assert wm.group.current_window is b
    wm.group.set_floating(b, False)
    assert b in wm.group.layout
    wm.group.remove(a)
    assert a.group is None and a not in wm.group.layout


def test_screen_indicator_in_config(tmp_path):
    from macintile.config import ScreenIndicator

    path = tmp_path / "config.py"
    path.write_text("")
    assert isinstance(confreader.load(path).screen_indicator, ScreenIndicator)
    path.write_text("screen_indicator = None\n")
    assert confreader.load(path).screen_indicator is None
    path.write_text(
        "from macintile.config import ScreenIndicator\n"
        "screen_indicator = ScreenIndicator(current='[{}]')\n"
    )
    ind = confreader.load(path).screen_indicator
    assert ind is not None and ind.current == "[{}]"
    for bad in (
        "screen_indicator = 'columns'\n",
        "from macintile.config import ScreenIndicator\n"
        "screen_indicator = ScreenIndicator(active='nope')\n",
    ):
        path.write_text(bad)
        with pytest.raises(confreader.ConfigError):
            confreader.load(path)


def test_click_desktop_on_empty_group_in_config(tmp_path):
    path = tmp_path / "config.py"
    path.write_text("")
    assert confreader.load(path).click_desktop_on_empty_group is False
    path.write_text("click_desktop_on_empty_group = True\n")
    assert confreader.load(path).click_desktop_on_empty_group is True
    path.write_text("click_desktop_on_empty_group = 'yes'\n")
    with pytest.raises(confreader.ConfigError, match="True or False"):
        confreader.load(path)


def test_group_matches_must_be_matches(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile.config import Group, Match\n"
        "groups = [Group('1', matches=[Match(app='Slack')])]\n"
    )
    (g,) = confreader.load(path).groups
    assert g.matches == [Match(app="Slack")]
    path.write_text(
        "from macintile.config import Group\n"
        "groups = [Group('1', matches=['Slack'])]\n"
    )
    with pytest.raises(confreader.ConfigError, match="not a Match"):
        confreader.load(path)


def test_a_group_layout_must_be_in_layouts(tmp_path):
    path = tmp_path / "config.py"
    path.write_text(
        "from macintile.config import Group\n"
        "from macintile.layout import Columns, MonadTall\n"
        "layouts = [Columns(), MonadTall()]\n"
        "groups = [Group('1', layout='MonadTall')]\n"
    )
    assert confreader.load(path).groups[0].layout == "MonadTall"
    path.write_text(
        "from macintile.config import Group\n"
        "groups = [Group('1', layout='monadtall')]\n"  # only Columns
    )
    with pytest.raises(confreader.ConfigError, match="no layout named"):
        confreader.load(path)


def test_groups_must_be_groups(tmp_path):
    path = tmp_path / "config.py"
    path.write_text("groups = ['1', '2']\n")
    with pytest.raises(confreader.ConfigError, match="not a Group"):
        confreader.load(path)


def test_a_slow_window_title_is_not_read_again_for_a_while(monkeypatch):
    from macintile import window as window_mod
    from macintile.window import Window

    now = [100.0]
    monkeypatch.setattr(window_mod, "_clock", lambda: now[0])
    reads = []

    class SlowAX:
        hung = False

        @property
        def title(self):
            reads.append(1)
            if self.hung:  # waits out the timeout, then gives up
                now[0] += 0.5
                return None
            return "Inbox"

    axw = SlowAX()
    win = Window(cast(Any, axw), None)
    assert win.name == "Inbox"
    axw.hung = True
    assert win.name == "Inbox"  # the last title, not ""
    assert win.name == "Inbox" and len(reads) == 2  # left alone meanwhile
    now[0] += window_mod.TITLE_BACKOFF + 1
    axw.hung = False
    assert win.name == "Inbox" and len(reads) == 3  # asked again later


@pytest.mark.parametrize(
    ("modifiers", "key", "sign"),
    [
        (["shift", "mod1"], "h", "\u2325\u21e7H"),  # in macOS's order
        (["cmd", "ctrl"], "Return", "\u2303\u2318\u21a9"),
        (["alt"], "slash", "\u2325/"),
        ([], "/", "/"),
        (["alt"], "f5", "\u2325F5"),
        (["alt"], "space", "\u2325Space"),
        ([], "Delete", "\u232b"),
    ],
)
def test_a_shortcut_as_macos_writes_it(modifiers, key, sign):
    assert keys.shortcut(modifiers, key) == sign


def test_every_key_has_a_sign():
    for name in keys.KEYCODES:
        assert len(keys.shortcut([], name)) == 1 or name in (
            "space",
            *(f"f{n}" for n in range(1, 13)),
        )
