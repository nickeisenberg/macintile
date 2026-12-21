"""Following apps and their windows: which apps run (NSWorkspace) and what
their windows do (AX observers). Reports the windows to manage and to
forget; knows nothing of groups or layouts."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any

import ApplicationServices as AS
from AppKit import NSApplicationActivationPolicyRegular, NSWorkspace

from macintile.native import ax, runloop
from macintile.native.events import AppObserver, observe_apps
from macintile.rules import Kind

log = logging.getLogger(__name__)

RECONCILE_DELAY = (
    0.1  # let new windows settle (subrole, size) before classifying
)
RETRY_DELAY = 0.25
RETRIES = 20  # apps that are still launching reject AX observers
HUNG_INTERVAL = 2.0  # how often an app that doesn't answer is asked again
SCAN_INTERVAL = 2.0  # catches apps NSWorkspace never announced

Classify = Callable[[ax.AXWindow], "Kind | None"]
# (windows to manage, keys of windows to forget, at startup?)
OnWindows = Callable[[list[tuple[ax.AXWindow, Kind]], list[Any], bool], None]


class _App:
    def __init__(self, app: ax.AXApp, observer: AppObserver) -> None:
        self.ax = app
        self.observer = observer
        self.managed: set[Any] = set()  # keys of windows reported to manage


def _running_apps() -> list[Any]:
    return list(NSWorkspace.sharedWorkspace().runningApplications())


class AppTracker:
    def __init__(
        self,
        classify: Classify,
        on_windows: OnWindows,
        on_focus: Callable[[], None],
        on_close: Callable[[], None],
        on_moved: Callable[[], None],
    ) -> None:
        self.classify = classify
        self.on_windows = on_windows
        self.on_focus = on_focus  # the OS moved focus
        self.on_close = on_close  # a window is closing; focus will jump
        self.on_moved = on_moved  # a window moved or resized (a drag, or us)
        self._apps: dict[int, _App] = {}
        self._adding: set[int] = set()  # pids with an attach/retry in flight
        self._ignored: set[int] = set()  # pids that never accepted an observer
        self._pending: set[int] = set()  # pids whose windows changed
        self._hung: set[int] = set()  # pids that didn't answer, asked again
        self._flush_scheduled = False
        self._observer: Any = None
        self._running = False

    def start(self) -> None:
        self._running = True
        self._observer = observe_apps(
            self._on_launched, self._on_terminated, self._on_activated
        )
        for running in _running_apps():
            self._add(running, initial=True)
        runloop.call_later(SCAN_INTERVAL, self._scan)

    def stop(self) -> None:
        self._running = False

    def rescan(self) -> None:
        for pid in list(self._apps):
            self._report(pid)

    def focused_window_key(self) -> Any:
        """The key of the OS-focused window, if it belongs to a tracked app."""
        pid = ax.focused_app_pid()
        app = self._apps.get(pid) if pid is not None else None
        if app is None:
            return None
        el = app.ax.focused_window_element()
        return ax.AXWindow(el, app.ax).key if el is not None else None

    # -- apps ---------------------------------------------------------------

    def _on_launched(self, running: Any) -> None:
        self._add(running)

    def _on_activated(self, running: Any) -> None:
        # Bare executables (e.g. a non-bundled alacritty) often never get a
        # launch notification; pick them up when they first come to the front.
        self._add(running)
        self.on_focus()

    def _on_terminated(self, running: Any) -> None:
        pid = running.processIdentifier()
        self._ignored.discard(pid)  # pids get reused
        self._hung.discard(pid)
        app = self._apps.pop(pid, None)
        if app is None:
            return
        app.observer.close()
        if app.managed:
            self.on_close()
            self.on_windows([], list(app.managed), False)

    def _scan(self) -> None:
        try:
            for running in _running_apps():
                self._add(running)
        except Exception:
            log.exception("app scan failed")
        finally:
            if self._running:
                runloop.call_later(SCAN_INTERVAL, self._scan)

    def _add(self, running: Any, initial: bool = False) -> None:
        # Checked every time: bare executables can turn into regular apps late.
        if running.activationPolicy() != NSApplicationActivationPolicyRegular:
            return
        pid = running.processIdentifier()
        if pid == os.getpid() or pid in self._apps or pid in self._adding:
            return
        if pid in self._ignored:
            return
        self._adding.add(pid)
        self._attach(running, initial, 0)

    def _attach(self, running: Any, initial: bool, attempt: int) -> None:
        """Observe an app, retrying while it is still launching."""
        pid = running.processIdentifier()
        app = ax.AXApp(
            pid, running.localizedName(), running.bundleIdentifier()
        )
        try:
            observer = AppObserver(pid, app.element, self._on_ax_event)
        except OSError as e:
            log.debug("%s", e)
            self._give_up(running)
            return
        if not observer.watch_app():
            observer.close()
            if attempt < RETRIES and not running.isTerminated():
                runloop.call_later(
                    RETRY_DELAY, self._attach, running, initial, attempt + 1
                )
            else:
                log.debug("giving up on %s", app)
                self._give_up(running)
            return
        self._adding.discard(pid)
        self._apps[pid] = _App(app, observer)
        log.debug("watching %s", app)
        self._report(pid, initial)

    def _give_up(self, running: Any) -> None:
        pid = running.processIdentifier()
        self._adding.discard(pid)
        if not running.isTerminated():  # a dead pid may be reused
            self._ignored.add(pid)

    # -- windows ------------------------------------------------------------

    def _on_ax_event(self, pid: int, element: Any, notification: str) -> None:
        if notification == AS.kAXFocusedWindowChangedNotification:
            self.on_focus()
            return
        if notification in (
            AS.kAXWindowMovedNotification,
            AS.kAXWindowResizedNotification,
        ):
            self.on_moved()
            return
        if notification == AS.kAXUIElementDestroyedNotification:
            self.on_close()
        self._pending.add(pid)
        if not self._flush_scheduled:
            self._flush_scheduled = True
            runloop.call_later(RECONCILE_DELAY, self._flush)

    def _flush(self) -> None:
        self._flush_scheduled = False
        pids, self._pending = self._pending, set()
        for pid in pids:
            try:
                self._report(pid)
            except Exception:
                log.exception("reconcile failed for pid %s", pid)

    def _report(self, pid: int, initial: bool = False) -> None:
        app = self._apps.get(pid)
        if app is None or pid in self._hung:
            return
        elements = app.ax.window_elements()
        if elements is None:
            # not "no windows": they stay as they are until it answers
            log.info("%s doesn't answer; keeping its windows", app.ax)
            self._hung.add(pid)
            runloop.call_later(HUNG_INTERVAL, self._ask_again, app, initial)
            return
        added, removed = self._diff(app, elements)
        if added or removed:
            self.on_windows(added, removed, initial)

    def _ask_again(self, app: _App, initial: bool) -> None:
        """Look at the windows of an app that hung, once it answers."""
        pid = app.ax.pid
        if not self._running or self._apps.get(pid) is not app:
            return  # stopped, or the app is gone
        if not app.ax.answers():
            runloop.call_later(HUNG_INTERVAL, self._ask_again, app, initial)
            return
        log.info("%s answers again", app.ax)
        self._hung.discard(pid)
        self._report(pid, initial)

    def _diff(
        self, app: _App, elements: list[Any]
    ) -> tuple[list[tuple[ax.AXWindow, Kind]], list[Any]]:
        """Compare an app's windows with what we manage: (new, gone)."""
        added: list[tuple[ax.AXWindow, Kind]] = []
        present: set[Any] = set()
        for el in elements:
            w = ax.AXWindow(el, app.ax)
            if w.key in app.managed:
                if not w.minimized:
                    present.add(w.key)
                continue
            try:
                kind = self.classify(w)
            except Exception:
                # not marked managed: looked at again on its next change
                log.exception("classifying %r failed", w)
                continue
            if kind is None:
                continue
            app.observer.watch_window(el)
            app.managed.add(w.key)
            present.add(w.key)
            added.append((w, kind))
        removed = [k for k in app.managed if k not in present]
        app.managed.difference_update(removed)
        return added, removed
