"""Thin wrappers over the macOS Accessibility (AX) API: apps and windows."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Generator
from typing import Any

import ApplicationServices as AS
from AppKit import (
    NSApplicationActivateIgnoringOtherApps,
    NSRunningApplication,
    NSWorkspace,
)
from Quartz import CGPoint, CGSize

from macintile.geometry import Rect
from macintile.native import skylight

log = logging.getLogger(__name__)

OK = AS.kAXErrorSuccess
MESSAGING_TIMEOUT = 0.5  # seconds; stops a hung app from freezing us
PROBE_TIMEOUT = 0.1  # to ask an app known to hang whether it is back


def is_trusted(prompt: bool = False) -> bool:
    """Whether this process has the Accessibility permission.

    Args:
        prompt: Ask macOS to show its permission dialog if not.
    """
    if prompt:
        opts = {AS.kAXTrustedCheckOptionPrompt: True}
        return bool(AS.AXIsProcessTrustedWithOptions(opts))
    return bool(AS.AXIsProcessTrusted())


def get(el: Any, attr: str) -> Any:
    err, val = AS.AXUIElementCopyAttributeValue(el, attr, None)
    return val if err == OK else None


def set_(el: Any, attr: str, value: Any) -> bool:
    return AS.AXUIElementSetAttributeValue(el, attr, value) == OK


_system_wide = AS.AXUIElementCreateSystemWide()
AS.AXUIElementSetMessagingTimeout(_system_wide, MESSAGING_TIMEOUT)


def focused_app_pid() -> int | None:
    """The focused app's pid.

    Accessibility knows best (it sees panels such as Spotlight), but it answers
    nothing while Chrome is focused: then ask NSWorkspace for the front app.
    """
    app = get(_system_wide, AS.kAXFocusedApplicationAttribute)
    if app is not None:
        err, pid = AS.AXUIElementGetPid(app, None)
        if err == OK:
            return pid
    front = NSWorkspace.sharedWorkspace().frontmostApplication()
    return front.processIdentifier() if front is not None else None


class AXApp:
    """An app, through the Accessibility API."""

    def __init__(
        self, pid: int, name: str | None, bundle_id: str | None
    ) -> None:
        self.pid = pid
        self.name = name
        self.bundle_id = bundle_id
        self.element = AS.AXUIElementCreateApplication(pid)
        AS.AXUIElementSetMessagingTimeout(self.element, MESSAGING_TIMEOUT)

    def window_elements(self) -> list[Any] | None:
        """The app's windows.

        None if it doesn't answer (it hangs), which says nothing about its
        windows.
        """
        err, val = AS.AXUIElementCopyAttributeValue(
            self.element, AS.kAXWindowsAttribute, None
        )
        if err == AS.kAXErrorCannotComplete:
            return None
        return list(val or []) if err == OK else []

    def answers(self) -> bool:
        """Whether an app that hung answers again.

        Asked with a short timeout: keys wait while we do.
        """
        AS.AXUIElementSetMessagingTimeout(self.element, PROBE_TIMEOUT)
        try:
            err, _ = AS.AXUIElementCopyAttributeValue(
                self.element, AS.kAXRoleAttribute, None
            )
        finally:
            AS.AXUIElementSetMessagingTimeout(self.element, MESSAGING_TIMEOUT)
        return err != AS.kAXErrorCannotComplete

    def focused_window_element(self) -> Any:
        """The app's focused window's element, or None."""
        return get(self.element, AS.kAXFocusedWindowAttribute)

    def activate(self) -> None:
        """Bring the app to the front."""
        if not set_(self.element, AS.kAXFrontmostAttribute, True):
            app = (
                NSRunningApplication.runningApplicationWithProcessIdentifier_(
                    self.pid
                )
            )
            if app is not None:
                app.activateWithOptions_(
                    NSApplicationActivateIgnoringOtherApps
                )

    @contextlib.contextmanager
    def no_enhanced_ui(self) -> Generator[None, None, None]:
        """Switch off AXEnhancedUserInterface while windows are placed.

        Apps with it on (set by some assistive tools) animate every move and
        resize.
        """
        enabled = get(self.element, "AXEnhancedUserInterface")
        if enabled:
            set_(self.element, "AXEnhancedUserInterface", False)
        try:
            yield
        finally:
            if enabled:
                set_(self.element, "AXEnhancedUserInterface", True)

    def __repr__(self) -> str:
        return f"<AXApp {self.name} pid={self.pid}>"


class AXWindow:
    """A window, through the Accessibility API: read and change it."""

    def __init__(self, element: Any, app: AXApp) -> None:
        self.element = element
        self.app = app
        self.wid = skylight.window_id(element)

    @property
    def key(self) -> Any:
        """Stable identity for this window."""
        return (self.app.pid, self.wid) if self.wid else ("el", self.element)

    # -- attributes ---------------------------------------------------------

    @property
    def app_name(self) -> str | None:
        return self.app.name

    @property
    def bundle_id(self) -> str | None:
        return self.app.bundle_id

    @property
    def title(self) -> str | None:
        return get(self.element, AS.kAXTitleAttribute)

    @property
    def role(self) -> str | None:
        return get(self.element, AS.kAXRoleAttribute)

    @property
    def subrole(self) -> str | None:
        return get(self.element, AS.kAXSubroleAttribute)

    @property
    def minimized(self) -> bool:
        return bool(get(self.element, AS.kAXMinimizedAttribute))

    @property
    def fullscreen(self) -> bool:
        return bool(get(self.element, "AXFullScreen"))

    @property
    def resizable(self) -> bool:
        err, settable = AS.AXUIElementIsAttributeSettable(
            self.element, AS.kAXSizeAttribute, None
        )
        return err == OK and bool(settable)

    def frame(self) -> Rect | None:
        """Where the window is, or None if the app doesn't say."""
        pos = get(self.element, AS.kAXPositionAttribute)
        size = get(self.element, AS.kAXSizeAttribute)
        if pos is None or size is None:
            return None
        _, p = AS.AXValueGetValue(pos, AS.kAXValueCGPointType, None)
        _, s = AS.AXValueGetValue(size, AS.kAXValueCGSizeType, None)
        return Rect(p.x, p.y, s.width, s.height)

    # -- actions ------------------------------------------------------------

    def _set_pos(self, x: float, y: float) -> None:
        v = AS.AXValueCreate(AS.kAXValueCGPointType, CGPoint(x, y))
        set_(self.element, AS.kAXPositionAttribute, v)

    def _set_size(self, w: float, h: float) -> None:
        v = AS.AXValueCreate(AS.kAXValueCGSizeType, CGSize(w, h))
        set_(self.element, AS.kAXSizeAttribute, v)

    def set_frame(self, r: Rect) -> None:
        """Move and resize the window to `r`, unless it is there already.

        Size, move, then size again: moving between displays can clamp the
        size.
        """
        r = r.rounded()
        cur = self.frame()
        if cur is not None and cur.close_to(r):
            return
        with self.app.no_enhanced_ui():
            # size, move, size: moving between displays can clamp the size
            self._set_size(r.w, r.h)
            self._set_pos(r.x, r.y)
            self._set_size(r.w, r.h)

    def move(self, x: float, y: float) -> None:
        """Move the window, keeping its size."""
        with self.app.no_enhanced_ui():
            self._set_pos(round(x), round(y))

    def raise_(self) -> None:
        AS.AXUIElementPerformAction(self.element, AS.kAXRaiseAction)

    def focus(self) -> None:
        if not (self.wid and skylight.focus_window(self.app.pid, self.wid)):
            log.debug("private focus unavailable for %r; using AX", self)
            set_(self.element, AS.kAXMainAttribute, True)
            self.app.activate()
        self.raise_()

    def close(self) -> None:
        """Press the window's close button."""
        button = get(self.element, AS.kAXCloseButtonAttribute)
        if button is not None:
            AS.AXUIElementPerformAction(button, AS.kAXPressAction)

    def __repr__(self) -> str:
        return f"<AXWindow {self.app.name} wid={self.wid}>"
