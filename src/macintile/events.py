"""Event sources: per-app AX observers and NSWorkspace notifications."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import ApplicationServices as AS
import objc
from AppKit import (
    NSApplicationDidChangeScreenParametersNotification,
    NSNotificationCenter,
    NSObject,
    NSWorkspace,
    NSWorkspaceApplicationKey,
    NSWorkspaceDidActivateApplicationNotification,
    NSWorkspaceDidLaunchApplicationNotification,
    NSWorkspaceDidTerminateApplicationNotification,
)
from CoreFoundation import (
    CFRunLoopAddSource,
    CFRunLoopGetMain,
    CFRunLoopRemoveSource,
    kCFRunLoopCommonModes,
)

log = logging.getLogger(__name__)

APP_NOTIFICATIONS = (
    AS.kAXWindowCreatedNotification,
    AS.kAXFocusedWindowChangedNotification,
)
WINDOW_NOTIFICATIONS = (
    AS.kAXUIElementDestroyedNotification,
    AS.kAXWindowMiniaturizedNotification,
    AS.kAXWindowDeminiaturizedNotification,
)
_REGISTERED = (AS.kAXErrorSuccess, AS.kAXErrorNotificationAlreadyRegistered)

AXHandler = Callable[[int, Any, str], None]


class AppObserver:
    """Delivers AX notifications for one application to ``handler(pid, element, name)``."""

    def __init__(self, pid: int, app_element: Any, handler: AXHandler) -> None:
        self.pid = pid
        self.app_element = app_element

        @objc.callbackFor(AS.AXObserverCreate)
        def callback(observer: Any, element: Any, notification: str, refcon: Any) -> None:
            try:
                handler(pid, element, str(notification))
            except Exception:
                log.exception("error handling %s for pid %s", notification, pid)

        self._callback = callback  # keep alive
        err, self._observer = AS.AXObserverCreate(pid, callback, None)
        if err != AS.kAXErrorSuccess:
            raise OSError(f"AXObserverCreate failed for pid {pid}: {err}")
        self._source = AS.AXObserverGetRunLoopSource(self._observer)
        CFRunLoopAddSource(CFRunLoopGetMain(), self._source, kCFRunLoopCommonModes)

    def watch_app(self) -> bool:
        """Subscribe to app-level notifications. False if the app isn't ready yet."""
        ok = True
        for name in APP_NOTIFICATIONS:
            err = AS.AXObserverAddNotification(self._observer, self.app_element, name, None)
            ok = ok and err in _REGISTERED
        return ok

    def watch_window(self, element: Any) -> None:
        for name in WINDOW_NOTIFICATIONS:
            AS.AXObserverAddNotification(self._observer, element, name, None)

    def close(self) -> None:
        CFRunLoopRemoveSource(CFRunLoopGetMain(), self._source, kCFRunLoopCommonModes)


class _WorkspaceObserver(NSObject):
    """Forwards NSWorkspace / NSApplication notifications to Python callbacks."""

    def initWithCallbacks_(self, callbacks: dict[str, Callable[..., None]]):
        self = objc.super(_WorkspaceObserver, self).init()
        if self is None:
            return None
        self.callbacks = callbacks
        return self

    @objc.python_method
    def _fire(self, name: str, *args: Any) -> None:
        try:
            self.callbacks[name](*args)
        except Exception:
            log.exception("error in %s handler", name)

    def appLaunched_(self, note: Any) -> None:
        self._fire("launched", note.userInfo()[NSWorkspaceApplicationKey])

    def appTerminated_(self, note: Any) -> None:
        self._fire("terminated", note.userInfo()[NSWorkspaceApplicationKey])

    def appActivated_(self, note: Any) -> None:
        self._fire("activated", note.userInfo()[NSWorkspaceApplicationKey])

    def screensChanged_(self, note: Any) -> None:
        self._fire("screens_changed")


def observe_workspace(
    launched: Callable[[Any], None],
    terminated: Callable[[Any], None],
    activated: Callable[[Any], None],
    screens_changed: Callable[[], None],
) -> Any:
    """Register for app launch/quit/activate and display changes.
    Returns the observer; keep a reference to it."""
    obs = _WorkspaceObserver.alloc().initWithCallbacks_(
        {
            "launched": launched,
            "terminated": terminated,
            "activated": activated,
            "screens_changed": screens_changed,
        }
    )
    wc = NSWorkspace.sharedWorkspace().notificationCenter()
    wc.addObserver_selector_name_object_(
        obs, "appLaunched:", NSWorkspaceDidLaunchApplicationNotification, None
    )
    wc.addObserver_selector_name_object_(
        obs, "appTerminated:", NSWorkspaceDidTerminateApplicationNotification, None
    )
    wc.addObserver_selector_name_object_(
        obs, "appActivated:", NSWorkspaceDidActivateApplicationNotification, None
    )
    NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
        obs, "screensChanged:", NSApplicationDidChangeScreenParametersNotification, None
    )
    return obs
