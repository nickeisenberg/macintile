"""Bar decorations: their checks, their room in the layout, and what they
draw (recorded)."""

from __future__ import annotations

from typing import Any

import pytest

from macintile import widget
from macintile.bar.layout import Block, layout
from macintile.canvas import Recording, replay
from macintile.decoration import (
    Border,
    Pill,
    Powerline,
    Slot,
    Underline,
    draw_all,
    shape_points,
)

BG = (0.0, 0.0, 0.0, 0.0)
CTX: Any = None  # TextBox ignores the context


def measure(text: str, w: object) -> float:
    return 8.0 * len(text)


def drawn(slots, height, bg):
    """Both layers' ops, under then over."""
    under, over = draw_all(slots, height, bg)
    return under + over


def slot(x, w, decos=(), bg=None, left=0.0, right=0.0):
    return Slot(x, w, left, right, tuple(decos), bg)


@pytest.mark.parametrize(
    "make",
    [
        lambda: Pill(color="red"),
        lambda: Pill(radius=-1),
        lambda: Pill(border=3),  # type: ignore[arg-type]
        lambda: Powerline(shape="wave"),
        lambda: Powerline(side="up"),
        lambda: Underline(position="middle"),
        lambda: Border(width="2"),  # type: ignore[arg-type]
    ],
)
def test_bad_options_fail_as_the_config_loads(make):
    with pytest.raises(ValueError):
        make()


def test_widgets_check_their_decorations():
    with pytest.raises(ValueError, match="decorations"):
        widget.TextBox("x", decorations=["pill"])
    with pytest.raises(ValueError, match="decorations"):
        widget.TextBox("x", decorations=Pill())
    assert widget.TextBox("x", decorations=[Pill()]).decorations


def test_pill_is_inset_and_round_ended():
    ops = drawn([slot(10, 50, [Pill(radius=99)])], 30, BG)
    assert ops == [
        ("rect", 12, 3, 46, 24, (42 / 255, 42 / 255, 56 / 255, 1), 12)
    ]


def test_pill_border_is_drawn_over_it():
    ops = drawn(
        [slot(0, 40, [Pill(border="#ffffff", border_width=1)])], 30, BG
    )
    assert [op[0] for op in ops] == ["rect", "frame"]


def test_grouped_pill_spans_touching_widgets_once():
    p = Pill(group=True)
    ops = drawn(
        [slot(0, 20, [p]), slot(20, 30, [p]), slot(50, 10, [p])], 30, BG
    )
    assert len(ops) == 1
    assert ops[0][1] == 2 and ops[0][3] == 60 - 4


def test_group_breaks_at_a_gap_and_at_another_pill():
    p = Pill(group=True)
    gap = drawn([slot(0, 20, [p]), slot(30, 20, [p])], 30, BG)
    other = drawn([slot(0, 20, [p]), slot(20, 20, [Pill(group=True)])], 30, BG)
    assert len(gap) == 2 and len(other) == 2


def test_ungrouped_pills_are_one_per_widget():
    p = Pill()
    assert len(drawn([slot(0, 20, [p]), slot(20, 20, [p])], 30, BG)) == 2


def test_powerline_takes_room_and_lays_out_wider():
    pl = Powerline()
    assert pl.room(30) == (0, 15)
    assert Powerline(side="left", size=6).room(30) == (6, 0)
    w = widget.TextBox("ab", padding=0, decorations=[pl])
    lay = layout([Block(0, w, w.safe_pieces(CTX))], [(0, 200)], measure, 30)
    box = lay.boxes[0]
    assert (box.w, box.left, box.right) == (16 + 15, 0, 15)
    assert lay.placed[0].x == 0


def test_left_room_moves_the_text_right():
    w = widget.TextBox("ab", padding=0, decorations=[Powerline(side="left")])
    lay = layout([Block(0, w, w.safe_pieces(CTX))], [(0, 200)], measure, 30)
    assert lay.placed[0].x == 15


def test_powerline_fills_its_room_with_the_next_widgets_colour():
    red, blue = (1.0, 0, 0, 1.0), (0, 0, 1.0, 1.0)
    pl = Powerline()
    ops = drawn(
        [slot(0, 45, [pl], red, right=15), slot(45, 20, (), blue)], 30, BG
    )
    assert ops[0] == ("rect", 30, 0, 15, 30, blue, 0)
    assert ops[1][0] == "polygon" and ops[1][2] == red
    assert ops[1][1] == ((30, 0), (45, 15), (30, 30))


def test_powerline_without_a_colour_draws_nothing():
    assert drawn([slot(0, 45, [Powerline()], right=15)], 30, BG) == []


def test_powerline_shapes():
    assert shape_points("slant", 10, 0, 5, 20, -1) == [
        (10, 0),
        (5, 0),
        (10, 20),
    ]
    arc = shape_points("round", 0, 0, 10, 20, 1)
    assert arc[0] == (0, 0) and arc[-1][1] == pytest.approx(20)
    assert max(x for x, _ in arc) == pytest.approx(10)


def test_underline_and_overline():
    under = drawn([slot(0, 40, [Underline(width=2)])], 30, BG)
    over = drawn([slot(0, 40, [Underline(width=2, position="top")])], 30, BG)
    assert under[0][:5] == ("line", 0, 29, 40, 29)
    assert over[0][:5] == ("line", 0, 1, 40, 1)


def test_border():
    ops = drawn([slot(0, 40, [Border(radius=4)])], 30, BG)
    assert ops[0][0] == "frame" and ops[0][1:5] == (2, 3, 36, 24)


def test_replace_is_checked():
    with pytest.raises(ValueError):
        Pill().replace(color="nope")


def test_recording_replays():
    rec = Recording()
    rec.rect(1, 2, 3, 4, (0, 0, 0, 1))
    rec.polygon([(0, 0), (1, 1), (0, 1)], (0, 0, 0, 1))
    again = Recording()
    replay(rec.ops, again)
    assert again.ops == rec.ops
    with pytest.raises(RuntimeError):
        rec.measure("x", None, 12)


def test_a_widget_with_nothing_to_show_has_no_decorations():
    from macintile.bar.manager import _decorations

    empty = widget.TextBox("", decorations=[Powerline()])
    shown = widget.TextBox("ab", decorations=[Pill()])
    blocks = [Block(0, empty, empty.safe_pieces(CTX))]
    blocks.append(Block(1, shown, shown.safe_pieces(CTX)))
    lay = layout(blocks, [(0, 200)], measure, 30)
    under, over = _decorations([empty, shown], lay, 30, BG)
    assert [op[0] for op in under] == ["rect"] and over == []


def bar_of(*widgets, width=400.0):
    from macintile.bar.manager import _decorations, _drawing

    blocks = [Block(i, w, w.safe_pieces(CTX)) for i, w in enumerate(widgets)]
    lay = layout(blocks, [(0, width)], measure, 30)
    fills, _, _ = _drawing(list(widgets), lay)
    return lay, fills, _decorations(list(widgets), lay, 30, BG)


def test_spacers_draw_no_decorations():
    p = Pill()
    _, _, (under, over) = bar_of(
        widget.Spacer(decorations=[p]),
        widget.Spacer(length=20, decorations=[p]),
        widget.TextBox("ab", decorations=[p]),
    )
    assert len(under) == 1 and over == []


def test_lines_and_outlines_go_over_the_background():
    w = widget.TextBox(
        "ab", background="#333333", decorations=[Underline(), Border(), Pill()]
    )
    _, fills, (under, over) = bar_of(w)
    assert [op[0] for op in under] == ["rect"]
    assert [op[0] for op in over] == ["line", "frame"]
    assert fills


def test_a_widget_cut_short_keeps_its_room_inside_it():
    first = widget.TextBox("a" * 10, padding=0)
    cut = widget.TextBox("abcdef", padding=0, decorations=[Powerline()])
    lay, fills, _ = bar_of(first, cut, width=85)
    box = lay.boxes[1]
    assert box.w == 5 and box.left + box.right <= box.w
    assert all(f.w > 0 for f in fills)


def test_grouped_powerline_takes_room_only_at_the_group_end():
    pl = Powerline(group=True)
    a = widget.TextBox("ab", padding=0, background="#444444", decorations=[pl])
    b = widget.TextBox("cd", padding=0, background="#444444", decorations=[pl])
    lay, _, (under, _) = bar_of(a, b)
    assert [(x.left, x.right) for x in lay.boxes] == [(0, 0), (0, 15)]
    assert lay.boxes[1].x == 16  # no gap between them
    assert sum(op[0] == "polygon" for op in under) == 1


def test_decorations_keep_to_a_floating_bars_band():
    under, _ = draw_all([slot(0, 40, [Pill(margin_y=2)])], 20, BG, top=6)
    assert under[0][2:5] == (8, 36, 16)  # y, w, h inside the band
