"""The AppKit event loop.

Macintile runs as a menu-bar-only app (no Dock icon), schedules work on the
loop, and quits cleanly on ctrl-c, SIGTERM, SIGHUP (its terminal closed) or a
quit command.
"""

from __future__ import annotations

import signal
from collections.abc import Callable
from typing import Any

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSObject,
)
from PyObjCTools import AppHelper, MachSignals

_delegate: Any = None  # kept alive for the app's lifetime
# quit cleanly, hidden windows put back on screen, on these
QUIT_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


class _Delegate(NSObject):
    def initWithCallback_(self, cb: Callable[[], None]):
        self = objc.super(_Delegate, self).init()
        if self is None:
            return None
        self.cb = cb
        return self

    def applicationWillTerminate_(self, note: Any) -> None:
        self.cb()


def init(on_quit: Callable[[], None]) -> None:
    """Set up the app.

    Args:
        on_quit: Runs before the process exits, however it is asked to (it may
            run more than once).
    """
    global _delegate
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    _delegate = _Delegate.alloc().initWithCallback_(on_quit)
    app.setDelegate_(_delegate)
    # AppHelper only installs its own SIGINT handler when it creates NSApp,
    # which we just did, so handle ctrl-c / SIGTERM / SIGHUP ourselves.
    for sig in QUIT_SIGNALS:
        MachSignals.signal(sig, lambda _sig: quit())


def run() -> None:
    """Run the event loop until `quit`."""
    try:
        AppHelper.runEventLoop()
    finally:
        if _delegate is not None:
            _delegate.cb()


def quit() -> None:
    NSApplication.sharedApplication().terminate_(None)


def call_later(delay: float, fn: Callable[..., Any], *args: Any) -> None:
    AppHelper.callLater(delay, fn, *args)


def call_soon(fn: Callable[..., Any], *args: Any) -> None:
    AppHelper.callAfter(fn, *args)
