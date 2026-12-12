import sys

import pytest

from macintile import color
from macintile.config import Group as GroupSpec
from macintile.group import Group
from macintile.layout import Columns, Floating

RED = (1.0, 0.0, 0.0, 1.0)


def test_parse_colour():
    assert color.parse("#ff0000") == RED
    assert color.parse("ff0000") == RED
    assert color.parse("#f00") == RED
    assert color.parse(["#ff0000", "#00ff00"]) == RED  # a qtile gradient
    assert color.parse("#ff000080")[3] == pytest.approx(128 / 255)
    for bad in ("", "#ff00", "#gg0000", "red", []):
        with pytest.raises(ValueError):
            color.parse(bad)


def test_bad_border_colour_fails_the_layout():
    with pytest.raises(ValueError):
        Columns(border_focus="nope")


def test_layout_border_defaults_are_qtiles():
    assert Columns().border_width == 2
    assert Columns().border_focus == "#881111"
    assert Floating().border_width == 1
    assert Floating().border_focus == "#0000ff"


class Win:
    hidden = False


def group(*layouts):
    return Group(None, GroupSpec("1"), list(layouts))


def test_border_of_follows_the_window_and_its_layout():
    g = group(Columns(border_focus="#f00", border_radius=12), Floating())
    tiled, floating, stranger = Win(), Win(), Win()
    g.add(tiled)
    g.add(floating, floating=True)
    assert g.border_of(tiled) == (2, RED, 12)
    # a floating window takes the Floating layout's border
    # with no radius given: the window's own (None)
    assert g.border_of(floating) == (1, (0.0, 0.0, 1.0, 1.0), None)
    assert g.border_of(stranger) is None
    g.fullscreen = tiled
    assert g.border_of(tiled) is None


def test_border_of_without_a_floating_layout_or_width():
    g = group(Columns(border_width=0))
    win = Win()
    g.add(win, floating=True)
    assert g.border_of(win) is None  # Columns' width, which is 0


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_corner_radius_of_no_window_is_none():
    from macintile.native import skylight

    assert skylight.corner_radius(0xFFFFFFF0) is None  # no such window
