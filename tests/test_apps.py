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


class Launching:
    """An app NSWorkspace knows, which may not answer yet."""

    def __init__(self):
        self.answers = self.accepts = self.terminated = False
        self.observed = 0

    def activationPolicy(self):
        return apps.NSApplicationActivationPolicyRegular

    def processIdentifier(self):
        return PID

    def localizedName(self):
        return "Slow"

    bundleIdentifier = localizedName

    def isTerminated(self):
        return self.terminated


@pytest.fixture
def launching(monkeypatch):
    """A tracker, an app being launched, the keys of the windows reported
    and the timers (not run)."""
    slow = Launching()
    timers: list[Any] = []
    reported: list[Any] = []

    class Observer:
        def __init__(self, pid, element, handler):
            slow.observed += 1

        def watch_app(self):
            return slow.accepts

        def watch_window(self, element):
            pass

        def close(self):
            pass

    def ax_app(pid, name, bundle_id):
        return SimpleNamespace(
            pid=pid,
            element=None,
            answers=lambda: slow.answers,
            window_elements=lambda: ["w"],
        )

    monkeypatch.setattr(
        apps.runloop, "call_later", lambda *args: timers.append(args)
    )
    monkeypatch.setattr(apps, "AppObserver", Observer)
    monkeypatch.setattr(apps.ax, "AXApp", ax_app)
    monkeypatch.setattr(apps.ax, "AXWindow", FakeWindow)

    def nothing():
        pass

    tracker = apps.AppTracker(
        lambda w: "tile",
        lambda added, removed, initial: reported.extend(
            w.key for w, _ in added
        ),
        nothing,
        nothing,
        nothing,
    )
    tracker._running = True
    return tracker, slow, reported, timers


def test_a_slow_app_is_managed_however_long_it_takes(launching):
    tracker, slow, reported, timers = launching
    tracker._add(cast(Any, slow))
    waited = 0.0
    while waited < 300:  # five minutes
        waited += timers[0][0]
        tracker._add(cast(Any, slow))  # the scan: no second attempt
        assert len(timers) == 1
        run_timer(timers)
    assert slow.observed == 0  # not until it answers: that would block
    slow.answers = True
    run_timer(timers)  # answers, but rejects observers yet
    assert reported == [] and slow.observed == 1
    slow.accepts = True
    run_timer(timers)
    assert reported == ["w"] and timers == []


def test_retries_get_slower():
    delays = [apps._retry_delay(i) for i in range(100)]
    assert delays == [0.25] * 20 + [2.0] * 60 + [30.0] * 20


@pytest.mark.parametrize("how", ["quits", "macintile stops"])
def test_a_slow_app_is_no_longer_asked_once(launching, how):
    tracker, slow, reported, timers = launching
    tracker._add(cast(Any, slow))
    if how == "quits":
        slow.terminated = True
    else:
        tracker.stop()
    slow.answers = slow.accepts = True
    run_timer(timers)
    assert timers == [] and reported == []
    assert PID not in tracker._ignored
