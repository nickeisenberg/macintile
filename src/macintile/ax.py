"""Thin wrappers over the macOS Accessibility (AX) API."""

from __future__ import annotations

import contextlib
import ctypes
import logging
import os
from collections.abc import Iterator
from typing import Any

import ApplicationServices as AS
import objc
from AppKit import NSScreen
from Quartz import CGPoint, CGSize

from .geometry import Rect

log = logging.getLogger(__name__)

OK = AS.kAXErrorSuccess
MESSAGING_TIMEOUT = 0.5  # seconds; stops a hung app from freezing us

# Private but long-stable API (used by yabai, AeroSpace, ...): AX element -> CGWindowID.
try:
    _lib = ctypes.cdll.LoadLibrary(
        "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
    )
    _get_window = _lib._AXUIElementGetWindow
    _get_window.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    _get_window.restype = ctypes.c_int32
except (OSError, AttributeError):  # pragma: no cover
    _get_window = None


class _PSN(ctypes.Structure):
    _fields_ = [("high", ctypes.c_uint32), ("low", ctypes.c_uint32)]


# Private SkyLight calls that focus one specific window, as yabai and
# AeroSpace do. Asking through AX (frontmost + main + raise) is often ignored
# when it comes from a background process, e.g. focusing the other monitor.
try:
    _sl = ctypes.cdll.LoadLibrary("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
    _set_front = _sl._SLPSSetFrontProcessWithOptions
    _set_front.argtypes = [ctypes.POINTER(_PSN), ctypes.c_uint32, ctypes.c_uint32]
    _set_front.restype = ctypes.c_int32
    _post_event = _sl.SLPSPostEventRecordTo
    _post_event.argtypes = [ctypes.POINTER(_PSN), ctypes.POINTER(ctypes.c_uint8)]
    _post_event.restype = ctypes.c_int32
    _get_psn = _lib.GetProcessForPID
    _get_psn.argtypes = [ctypes.c_int, ctypes.POINTER(_PSN)]
    _get_psn.restype = ctypes.c_int32
except (OSError, AttributeError, NameError):  # pragma: no cover
    _set_front = _post_event = _get_psn = None

_CPS_USER_GENERATED = 0x200


def _focus_private(pid: int, wid: int) -> bool:
    """Make ``wid`` of ``pid`` the key window of the front app (yabai's way)."""
    if _set_front is None or _post_event is None or _get_psn is None:
        return False
    psn = _PSN()
    if _get_psn(pid, ctypes.byref(psn)) != OK:
        return False
    if _set_front(ctypes.byref(psn), wid, _CPS_USER_GENERATED) != OK:
        return False
    # Synthesised "make key window" event records.
    buf = (ctypes.c_uint8 * 0xF8)()
    buf[0x04] = 0xF8
    buf[0x3A] = 0x10
    for i, b in enumerate(wid.to_bytes(4, "little")):
        buf[0x3C + i] = b
    for i in range(0x20, 0x30):
        buf[i] = 0xFF
    buf[0x08] = 0x01
    _post_event(ctypes.byref(psn), buf)
    buf[0x08] = 0x02
    _post_event(ctypes.byref(psn), buf)
    return True


def is_trusted(prompt: bool = False) -> bool:
    if prompt:
        opts = {AS.kAXTrustedCheckOptionPrompt: True}
        return bool(AS.AXIsProcessTrustedWithOptions(opts))
    return bool(AS.AXIsProcessTrusted())


def get(el: Any, attr: str) -> Any:
    err, val = AS.AXUIElementCopyAttributeValue(el, attr, None)
    return val if err == OK else None


def set_(el: Any, attr: str, value: Any) -> bool:
    return AS.AXUIElementSetAttributeValue(el, attr, value) == OK


def window_id(el: Any) -> int | None:
    if _get_window is None:
        return None
    wid = ctypes.c_uint32()
    err = _get_window(ctypes.c_void_p(objc.pyobjc_id(el)), ctypes.byref(wid))
    return wid.value if err == OK and wid.value else None


def element_pid(el: Any) -> int | None:
    err, pid = AS.AXUIElementGetPid(el, None)
    return pid if err == OK else None


_system_wide = AS.AXUIElementCreateSystemWide()
AS.AXUIElementSetMessagingTimeout(_system_wide, MESSAGING_TIMEOUT)


def focused_app_pid() -> int | None:
    app = get(_system_wide, AS.kAXFocusedApplicationAttribute)
    return element_pid(app) if app is not None else None


_CPS_NO_WINDOWS = 0x400


def user_switched_focus(within: float = 1.0) -> bool:
    """Whether a focus change was likely the user's doing: a mouse click in
    the last ``within`` seconds, or cmd held (cmd-tab)."""
    import Quartz

    state = Quartz.kCGEventSourceStateHIDSystemState
    for kind in (Quartz.kCGEventLeftMouseDown, Quartz.kCGEventRightMouseDown):
        if Quartz.CGEventSourceSecondsSinceLastEventType(state, kind) < within:
            return True
    return bool(Quartz.CGEventSourceFlagsState(state) & Quartz.kCGEventFlagMaskCommand)


def focus_self() -> None:
    """Make this (windowless) process the front app, so keystrokes go
    nowhere; how an empty group or screen gets "focus"."""
    if _set_front is not None and _get_psn is not None:
        psn = _PSN()
        if _get_psn(os.getpid(), ctypes.byref(psn)) == OK:
            if _set_front(ctypes.byref(psn), 0, _CPS_NO_WINDOWS) == OK:
                return
    from AppKit import NSApplication

    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)


def screen_rects() -> list[tuple[Rect, Rect]]:
    """(usable rect, full frame) per display in AX coordinates.
    The primary display (with the menu bar) comes first, then left to right."""
    screens = list(NSScreen.screens())
    if not screens:
        return []
    primary_h = screens[0].frame().size.height

    def conv(r: Any) -> Rect:
        return Rect(
            r.origin.x,
            primary_h - (r.origin.y + r.size.height),
            r.size.width,
            r.size.height,
        )

    out = [(conv(s.visibleFrame()), conv(s.frame())) for s in screens]
    return out[:1] + sorted(out[1:], key=lambda r: (r[1].x, r[1].y))


class AXApp:
    def __init__(self, pid: int, name: str | None, bundle_id: str | None) -> None:
        self.pid = pid
        self.name = name
        self.bundle_id = bundle_id
        self.element = AS.AXUIElementCreateApplication(pid)
        AS.AXUIElementSetMessagingTimeout(self.element, MESSAGING_TIMEOUT)

    def window_elements(self) -> list[Any]:
        return list(get(self.element, AS.kAXWindowsAttribute) or [])

    def focused_window_element(self) -> Any:
        return get(self.element, AS.kAXFocusedWindowAttribute)

    @contextlib.contextmanager
    def no_enhanced_ui(self) -> Iterator[None]:
        """Apps with AXEnhancedUserInterface on (set by some assistive tools)
        animate every move/resize; switch it off while we place windows."""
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
    def __init__(self, element: Any, app: AXApp) -> None:
        self.element = element
        self.app = app
        self.wid = window_id(element)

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
        with self.app.no_enhanced_ui():
            self._set_pos(round(x), round(y))

    def raise_(self) -> None:
        AS.AXUIElementPerformAction(self.element, AS.kAXRaiseAction)

    def focus(self) -> None:
        if self.wid and _focus_private(self.app.pid, self.wid):
            self.raise_()
            return
        log.debug("private focus unavailable for %r; using AX", self)
        set_(self.element, AS.kAXMainAttribute, True)
        self.raise_()
        if not set_(self.app.element, AS.kAXFrontmostAttribute, True):
            from AppKit import NSApplicationActivateIgnoringOtherApps, NSRunningApplication

            app = NSRunningApplication.runningApplicationWithProcessIdentifier_(self.app.pid)
            if app is not None:
                app.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)

    def close(self) -> None:
        button = get(self.element, AS.kAXCloseButtonAttribute)
        if button is not None:
            AS.AXUIElementPerformAction(button, AS.kAXPressAction)

    def __repr__(self) -> str:
        return f"<AXWindow {self.app.name} wid={self.wid}>"
