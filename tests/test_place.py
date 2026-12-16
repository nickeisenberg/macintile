"""A window that comes out smaller than its place is placed again."""

from __future__ import annotations

from typing import Any

from macintile.core import manager as wm_module
from macintile.core.manager import WindowManager
from macintile.geometry import Rect
from macintile.window import Window

TILE = Rect(-90, -1045, 1916, 1043)


class CappedAX:
    """An app window whose width is capped the first ``capped`` times it
    is sized, as when it still counts itself on the display it opened on."""

    def __init__(self, capped: int, cap: float = 1818):
        self.capped = capped
        self.cap = cap
        self.rect: Rect | None = None
        self.sets = 0

    def set_frame(self, r: Rect) -> None:
        self.sets += 1
        w = min(r.w, self.cap) if self.sets <= self.capped else r.w
        self.rect = Rect(r.x, r.y, w, r.h)

    def frame(self) -> Rect | None:
        return self.rect


def placed(capped: int, monkeypatch) -> tuple[Window, CappedAX, list[Any]]:
    later: list[Any] = []
    monkeypatch.setattr(
        wm_module.runloop,
        "call_later",
        lambda d, fn, *a: later.append((fn, a)),
    )
    wm = WindowManager.__new__(WindowManager)
    ax = CappedAX(capped)
    win = Window(ax, wm)  # type: ignore[arg-type]
    win.group = object()  # type: ignore[assignment]
    wm.place_window(win, TILE)
    return win, ax, later


def run(later: list[Any]) -> None:
    while later:
        fn, args = later.pop(0)
        fn(*args)


def test_a_capped_window_is_placed_again(monkeypatch):
    _win, ax, later = placed(1, monkeypatch)
    assert ax.rect is not None and ax.rect.w == 1818
    run(later)
    assert ax.rect == TILE and ax.sets == 2


def test_placing_again_gives_up(monkeypatch):
    _win, ax, later = placed(99, monkeypatch)  # an app that won't
    run(later)
    assert ax.sets == 1 + wm_module.PLACE_TRIES


def test_a_window_that_fits_is_left_alone(monkeypatch):
    _win, ax, later = placed(0, monkeypatch)
    assert later == [] and ax.sets == 1


def test_not_again_once_placed_elsewhere_or_hidden(monkeypatch):
    win, ax, later = placed(1, monkeypatch)
    win.placed = Rect(0, 0, 100, 100)  # a new layout since
    run(later)
    assert ax.sets == 1
    win, ax, later = placed(1, monkeypatch)
    win.hidden = True  # its group was hidden since
    run(later)
    assert ax.sets == 1
