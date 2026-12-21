import itertools
from typing import Any, cast

import pytest

from macintile.geometry import Rect
from macintile.layout import Columns, Floating

SCREEN = Rect(0, 0, 1000, 800)


def rects(layout):
    return {w: r for w, r in layout.arrange(SCREEN)}


def test_two_columns_split_evenly():
    lay = Columns()
    lay.add_client("a")
    lay.add_client("b")
    r = rects(lay)
    assert r["a"] == Rect(0, 0, 500, 800)
    assert r["b"] == Rect(500, 0, 500, 800)


def test_third_window_stacks_in_current_column():
    lay = Columns()
    for w in "abc":
        lay.add_client(w)
    r = rects(lay)
    # c inserted above b (insert_position=0) in the right column
    assert r["c"] == Rect(500, 0, 500, 400)
    assert r["b"] == Rect(500, 400, 500, 400)
    assert r["a"] == Rect(0, 0, 500, 800)


def test_margin_and_single_window():
    lay = Columns(margin=3)
    lay.add_client("a")
    assert rects(lay)["a"] == Rect(3, 3, 994, 794)


def test_focus_left_right_wraps():
    lay = Columns()
    lay.add_client("a")
    lay.add_client("b")
    assert lay.current_window == "b"
    lay.left()
    assert lay.current_window == "a"
    lay.left()
    assert lay.current_window == "b"


def test_shuffle_right_creates_column_and_left_merges():
    lay = Columns()
    for w in "abc":
        lay.add_client(w)  # [a] [c, b]
    lay.focus("c")
    lay.shuffle_right()  # [a] [b] [c]
    assert len(lay.columns) == 3
    assert lay.current_window == "c"
    lay.shuffle_left()  # [a] [b, c] ... c joins b's column
    assert len(lay.columns) == 2
    assert set(lay.columns[1].clients) == {"b", "c"}


def test_grow_and_normalize():
    lay = Columns()
    lay.add_client("a")
    lay.add_client("b")
    lay.grow_left()
    assert [c.width for c in lay.columns] == [90, 110]
    lay.normalize()
    assert [c.width for c in lay.columns] == [100, 100]


def test_remove_drops_empty_column_and_returns_next_focus():
    lay = Columns()
    lay.add_client("a")
    lay.add_client("b")
    assert lay.remove("b") == "a"
    assert len(lay.columns) == 1
    assert rects(lay)["a"] == Rect(0, 0, 1000, 800)


def test_stacked_column_hides_others():
    lay = Columns()
    for w in "abc":
        lay.add_client(w)
    lay.toggle_split()  # right column now stacked, c current
    r = rects(lay)
    assert r["c"] == Rect(500, 0, 500, 800)
    assert r["b"] is None


def test_clone_is_empty_with_same_options():
    lay = Columns(margin=5, num_columns=3)
    lay.add_client("a")
    c = lay.clone()  # a Columns: clone keeps the type
    assert c.get_windows() == [] and c.margin == 5 and c.num_columns == 3


def test_unknown_options_fail_but_qtiles_are_accepted():
    Columns(border_normal="#000000", border_on_single=True)  # qtile's
    with pytest.raises(TypeError):
        Columns(**cast(Any, {"marign": 3}))
    with pytest.raises(TypeError):
        Floating(**cast(Any, {"margin": 3}))  # only Columns has a margin


def shown(layout) -> dict[Any, Rect]:
    return {w: r for w, r in layout.arrange(SCREEN) if r is not None}


class Sized:
    """A window with a minimum size, like Chrome's 500x375."""

    def __init__(self, name, min_size=(0.0, 0.0)):
        self.name = name
        self.min_size = min_size

    def __repr__(self):
        return self.name


def test_split_honours_minimums():
    from macintile.layout.base import split

    assert split(0, 900, [1, 1, 1], [0, 0, 0]) == [
        (0, 300),
        (300, 300),
        (600, 300),
    ]
    assert split(0, 900, [1, 1, 1], [375, 0, 0]) == [
        (0, 375),
        (375, 263),
        (638, 262),
    ]
    # the minimums do not fit: each gets its own, overlapping evenly
    assert split(0, 1050, [1, 1, 1], [375] * 3) == [
        (0, 375),
        (338, 375),
        (675, 375),
    ]


def test_stacked_windows_with_a_minimum_height_do_not_overlap():
    lay = Columns(num_columns=1, margin=4)
    chrome = [Sized(f"c{i}", (500, 375)) for i in range(2)]
    other = Sized("t")
    for w in [*chrome, other]:
        lay.add_client(w)
    r = shown(lay)
    for w in chrome:
        assert r[w].h >= 375
    ordered = sorted(r.values(), key=lambda q: q.y)
    for a, b in itertools.pairwise(ordered):
        assert a.bottom <= b.y
    assert ordered[-1].bottom <= SCREEN.bottom


def test_column_minimum_width():
    lay = Columns(num_columns=3)
    a, b, c = Sized("a", (500, 0)), Sized("b"), Sized("c")
    for w in (a, b, c):
        lay.add_client(w)
    r = shown(lay)
    assert r[a].w >= 500
    assert sum(q.w for q in r.values()) == SCREEN.w


def test_closing_a_window_leaves_no_height_below_the_minimum():
    lay = Columns(num_columns=1)
    for w in "bmt":
        lay.add_client(w)  # each above the last: t, m, b
    lay.cc.heights = {"t": 10, "m": 10, "b": 280}
    lay.remove("t")
    assert lay.cc.heights == {"m": 10, "b": 190}
    lay.focus("m")
    lay.grow_down()  # works at once
    assert lay.cc.heights == {"m": 20, "b": 180}


def test_closing_a_column_leaves_no_width_below_the_minimum():
    lay = Columns(num_columns=3)
    for w in "abc":
        lay.add_client(w)
    for col, width in zip(lay.columns, (10, 10, 280), strict=True):
        col.width = width
    lay.remove("a")
    assert [col.width for col in lay.columns] == [10, 190]


def test_moving_a_tall_window_leaves_no_height_below_the_minimum():
    lay = Columns(num_columns=2)
    for w in "abcd":
        lay.add_client(w)
    left, right = lay.columns
    left.heights = {"a": 100}
    right.heights = {"d": 280, "c": 10, "b": 10}
    lay.focus("d")
    lay.shuffle_left()
    for col in lay.columns:
        assert min(col.heights.values()) >= 10
        assert sum(col.heights.values()) == 100 * len(col)


@pytest.mark.parametrize(
    "delta, shares, expected",
    [
        (50, [100, 50], [125, 75]),  # as before: spread evenly
        (-5, [100, 100], [97, 98]),
        (-90, [10, 10, 270], [10, 10, 180]),
        (-90, [55, 55, 280], [25, 25, 250]),
        (-100, [100, 100, 100], [66, 67, 67]),
    ],
)
def test_spread(delta, shares, expected):
    from macintile.layout.columns import _spread

    assert _spread(delta, shares) == expected
