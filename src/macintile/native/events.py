"""Event sources: per-app AX observers, and app / display notifications."""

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
    AS.kAXWindowMovedNotification,
    AS.kAXWindowResizedNotification,
)
_REGISTERED = (AS.kAXErrorSuccess, AS.kAXErrorNotificationAlreadyRegistered)

AXHandler = Callable[[int, Any, str], None]


class AppObserver:
    """Delivers one app's AX notifications to `handler(pid, element, name)`."""

    def __init__(self, pid: int, app_element: Any, handler: AXHandler) -> None:
        self.pid = pid
        self.app_element = app_element

        @objc.callbackFor(AS.AXObserverCreate)
        def callback(
            observer: Any, element: Any, notification: str, refcon: Any
        ) -> None:
            try:
                handler(pid, element, str(notification))
            except Exception:
                log.exception(
                    "error handling %s for pid %s", notification, pid
                )

        self._callback = callback  # keep alive
        err, self._observer = AS.AXObserverCreate(pid, callback, None)
        if err != AS.kAXErrorSuccess:
            raise OSError(f"AXObserverCreate failed for pid {pid}: {err}")
        self._source = AS.AXObserverGetRunLoopSource(self._observer)
        CFRunLoopAddSource(
            CFRunLoopGetMain(), self._source, kCFRunLoopCommonModes
        )

    def watch_app(self) -> bool:
        """Subscribe to app-level notifications.

        False if the app isn't ready yet. Stops at the first that fails: an app
        that hangs holds up each.
        """
        for name in APP_NOTIFICATIONS:
            err = AS.AXObserverAddNotification(
                self._observer, self.app_element, name, None
            )
            if err not in _REGISTERED:
                return False
        return True

    def watch_window(self, element: Any) -> None:
        for name in WINDOW_NOTIFICATIONS:
            AS.AXObserverAddNotification(self._observer, element, name, None)

    def close(self) -> None:
        CFRunLoopRemoveSource(
            CFRunLoopGetMain(), self._source, kCFRunLoopCommonModes
        )


class _Observer(NSObject):
    """Forwards notifications to Python callbacks, by name."""

    def initWithCallbacks_(self, callbacks: dict[str, Callable[..., None]]):
        self = objc.super(_Observer, self).init()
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


AppCallback = Callable[[Any], None]  # gets an NSRunningApplication


def _observer(callbacks: dict[str, Callable[..., None]]) -> _Observer:
    obs = _Observer.alloc().initWithCallbacks_(callbacks)
    if obs is None:  # Cocoa's init returns nil when it fails
        raise RuntimeError("could not create a notification observer")
    return obs


def observe_apps(
    launched: AppCallback, terminated: AppCallback, activated: AppCallback
) -> Any:
    """Call back on app launch, quit and activation.

    Returns the observer; keep a reference to it.
    """
    obs = _observer(
        {
            "launched": launched,
            "terminated": terminated,
            "activated": activated,
        }
    )
    center = NSWorkspace.sharedWorkspace().notificationCenter()
    for selector, name in (
        ("appLaunched:", NSWorkspaceDidLaunchApplicationNotification),
        ("appTerminated:", NSWorkspaceDidTerminateApplicationNotification),
        ("appActivated:", NSWorkspaceDidActivateApplicationNotification),
    ):
        center.addObserver_selector_name_object_(obs, selector, name, None)
    return obs


def observe_screens(changed: Callable[[], None]) -> Any:
    """Call back when displays are added, removed or rearranged.

    Returns the observer; keep a reference to it.
    """
    obs = _observer({"screens_changed": changed})
    NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
        obs,
        "screensChanged:",
        NSApplicationDidChangeScreenParametersNotification,
        None,
    )
    return obs
