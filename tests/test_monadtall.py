import itertools
from typing import Any, cast

import pytest

from macintile.geometry import Rect
from macintile.layout import MonadTall

SCREEN = Rect(0, 0, 1000, 800)


def rects(layout) -> dict[Any, Rect]:
    out = {}
    for win, r in layout.arrange(SCREEN):
        assert r is not None  # MonadTall hides no window
        out[win] = r
    return out


def make(n, **opts):
    lay = MonadTall(**opts)
    for w in "abcdef"[:n]:
        lay.add_client(w)
    return lay


def test_one_window_fills_the_screen():
    assert rects(make(1)) == {"a": SCREEN}
    lay = make(1, margin=4, single_margin=0)
    assert rects(lay)["a"] == SCREEN


def test_main_and_stack():
    r = rects(make(3))
    assert r["a"] == Rect(0, 0, 500, 800)
    assert r["b"] == Rect(500, 0, 500, 400)
    assert r["c"] == Rect(500, 400, 500, 400)


def test_stack_fills_the_height_despite_rounding():
    r = rects(make(4))  # 800 / 3 does not divide evenly
    stack = [r[w] for w in "bcd"]
    assert stack[0].y == 0 and stack[-1].bottom == 800
    for upper, lower in itertools.pairwise(stack):
        assert upper.bottom == lower.y


def test_new_windows_go_after_the_focused_one():
    lay = make(3)
    lay.focus("a")
    lay.add_client("x")
    assert lay.get_windows() == ["a", "x", "b", "c"]
    assert lay.current_window == "x"


@pytest.mark.parametrize(
    ("position", "order"),
    [
        ("top", ["x", "a", "b"]),
        ("bottom", ["a", "b", "x"]),
        ("before_current", ["a", "x", "b"]),
        ("after_current", ["a", "b", "x"]),
    ],
)
def test_new_client_position(position, order):
    lay = make(2)  # a b, b focused
    lay.new_client_position = position
    lay.add_client("x")
    assert lay.get_windows() == order


def test_flip_and_align_right():
    lay = make(2)
    lay.flip()
    r = rects(lay)
    assert r["a"] == Rect(500, 0, 500, 800)
    assert r["b"] == Rect(0, 0, 500, 800)
    assert rects(make(2, align=MonadTall._right)) == r


def test_left_right_between_main_and_last_secondary():
    lay = make(3)  # c focused
    lay.left()
    assert lay.current_window == "a"
    lay.left()  # nothing further left
    assert lay.current_window == "a"
    lay.right()  # back to the secondary window last focused
    assert lay.current_window == "c"


def test_up_down_next_previous():
    lay = make(3)
    lay.up()
    assert lay.current_window == "b"
    lay.up()
    lay.up()
    assert lay.current_window == "a"  # stops at the top
    lay.previous()
    assert lay.current_window == "c"  # wraps


def test_swap_main_and_shuffle():
    lay = make(3)  # c focused
    lay.swap_main()
    assert lay.get_windows() == ["c", "b", "a"]
    assert lay.current_window == "c"
    lay.shuffle_down()
    assert lay.get_windows() == ["b", "c", "a"]
    lay.shuffle_left()  # c to the main side: swaps with the main one
    assert lay.get_windows() == ["c", "b", "a"]


def test_grow_main_stays_within_limits():
    lay = make(2)
    lay.focus("a")
    for _ in range(20):
        lay.grow()
    assert lay.ratio == pytest.approx(0.75)
    for _ in range(20):
        lay.grow_left()  # main on the left: its edge moves left
    assert lay.ratio == pytest.approx(0.25)
    lay.reset()
    assert lay.ratio == 0.5


def test_grow_secondary_takes_from_the_others_down_to_the_minimum():
    lay = make(3)  # c focused
    rects(lay)
    lay.grow()
    r = rects(lay)
    assert r["c"].h == 420 and r["b"].h == 380
    lay.maximize()
    r = rects(lay)
    assert r["b"].h == 85  # min_secondary_size
    lay.normalize()
    assert rects(lay)["b"].h == 400


def test_remove_keeps_focus_sensible():
    lay = make(3)
    lay.focus("b")
    assert lay.remove("a") == "b"
    assert lay.get_windows() == ["b", "c"]
    assert lay.remove("c") == "b"
    assert lay.remove("b") is None


def test_clone_and_bad_options():
    lay = make(2, ratio=0.6, margin=3)
    c = lay.clone()
    assert c.get_windows() == [] and c.ratio == 0.6 and c.margin == 3
    with pytest.raises(ValueError):
        MonadTall(ratio=0.9)
    with pytest.raises(ValueError):
        MonadTall(new_client_position=cast(Any, "middle"))
    with pytest.raises(TypeError):
        MonadTall(**cast(Any, {"rato": 0.5}))


def test_focus_moves_after_a_window_is_swapped_into_main():
    lay = make(4)  # a main; b c d stacked, d focused
    lay.shuffle_left()  # d becomes main, a goes to d's spot
    assert lay.get_windows() == ["d", "b", "c", "a"]
    assert lay.current_window == "d"
    lay.right()  # back to the stack: the window that left main
    assert lay.current_window == "a"
    lay.left()
    lay.swap_main()  # from main: swap with that same window
    assert lay.get_windows() == ["a", "b", "c", "d"]
    lay.right()
    assert lay.current_window == "d"


class Sized:
    def __init__(self, name, min_size=(0.0, 0.0)):
        self.name = name
        self.min_size = min_size


def test_secondary_minimum_height_and_widths():
    lay = MonadTall()
    main = Sized("main", (600, 0))
    sec = [Sized("a", (0, 375)), Sized("b", (0, 375)), Sized("c")]
    for w in (main, *sec):
        lay.add_client(w)
    lay.clients = [main, *sec]
    r = rects(lay)
    assert r[main].w >= 600
    assert r[sec[0]].h >= 375 and r[sec[1]].h >= 375
    ys = sorted((r[w].y, r[w].bottom) for w in sec)
    for (_, bottom), (top, _) in itertools.pairwise(ys):
        assert bottom <= top
