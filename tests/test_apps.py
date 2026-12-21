"""Following apps' windows: an app that hangs keeps its windows."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from macintile.native import apps

PID = 7


class FakeApp:
    """An app's Accessibility side; ``windows`` None: it hangs."""

    pid = PID

    def __init__(self, *windows):
        self.windows: Any = list(windows)
        self.asked = 0

    def window_elements(self):
        self.asked += 1
        return self.windows

    def answers(self):
        return self.windows is not None


class FakeWindow:
    minimized = False

    def __init__(self, element, app):
        self.key = element


@pytest.fixture
def tracked(monkeypatch):
    """A tracker of one app with windows a and b, already reported: the
    tracker, the app, what is reported and the timers (not run)."""
    timers: list[Any] = []
    reports: list[Any] = []
    monkeypatch.setattr(
        apps.runloop, "call_later", lambda *args: timers.append(args)
    )
    monkeypatch.setattr(apps.ax, "AXWindow", FakeWindow)

    def on_windows(added, removed, initial):
        reports.append(([w.key for w, _ in added], removed))

    def nothing():
        pass

    tracker = apps.AppTracker(
        lambda w: "tile", on_windows, nothing, nothing, nothing
    )
    tracker._running = True
    app = FakeApp("a", "b")
    observer = SimpleNamespace(
        watch_window=lambda el: None, close=lambda: None
    )
    tracker._apps[PID] = apps._App(cast(Any, app), cast(Any, observer))
    tracker.rescan()
    assert reports.pop() == (["a", "b"], [])
    return tracker, app, reports, timers


def run_timer(timers):
    _, fn, *args = timers.pop(0)
    fn(*args)


def test_a_hung_app_keeps_its_windows_until_it_answers(tracked):
    tracker, app, reports, timers = tracked
    app.windows = None
    tracker.rescan()
    assert reports == [] and len(timers) == 1
    run_timer(timers)  # still hangs: asked again later
    assert reports == [] and len(timers) == 1
    app.windows = ["b", "c"]  # a closed and c opened meanwhile
    run_timer(timers)
    assert reports == [(["c"], ["a"])] and timers == []


def test_a_hung_app_is_not_asked_by_every_event(tracked):
    tracker, app, _, timers = tracked
    app.windows = None
    app.asked = 0
    for _ in range(3):
        tracker.rescan()
    assert app.asked == 1 and len(timers) == 1


def test_an_app_that_quits_while_it_hangs_is_forgotten(tracked):
    tracker, app, reports, timers = tracked
    app.windows = None
    tracker.rescan()
    tracker._on_terminated(SimpleNamespace(processIdentifier=lambda: PID))
    (added, removed) = reports.pop()
    assert added == [] and sorted(removed) == ["a", "b"]
    run_timer(timers)
    assert reports == [] and timers == [] and not tracker._hung


def test_an_app_that_closes_all_its_windows_is_not_hung(tracked):
    tracker, app, reports, timers = tracked
    app.windows = []
    tracker.rescan()
    (added, removed) = reports.pop()
    assert added == [] and sorted(removed) == ["a", "b"] and timers == []
