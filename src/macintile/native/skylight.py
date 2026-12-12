"""Private macOS APIs, called through ctypes: long-stable, and used the same
way by yabai and AeroSpace.

* ``window_id``: an AX element's CGWindowID (``_AXUIElementGetWindow``).
* ``focus_window``: make one specific window key. Asking through AX
  (frontmost + main + raise) is often ignored when it comes from a
  background process, e.g. to focus a window on the other monitor.
* ``focus_self``: make this windowless process the front app.
* ``corner_radius``: how rounded a window's corners are (macOS 26 rounds
  each app's windows by its own amount).

Each returns a "did it work" value so callers can fall back to public API.
"""

from __future__ import annotations

import ctypes
import os
from typing import Any

import objc
from AppKit import NSArray, NSNumber

_OK = 0
_CPS_USER_GENERATED = 0x200
_CPS_NO_WINDOWS = 0x400


class _PSN(ctypes.Structure):
    """A ProcessSerialNumber."""

    _fields_ = [("high", ctypes.c_uint32), ("low", ctypes.c_uint32)]


def _load(path: str) -> Any:
    try:
        return ctypes.cdll.LoadLibrary(path)
    except OSError:  # pragma: no cover
        return None


def _bind(
    lib: Any, name: str, argtypes: list, restype: Any = ctypes.c_int32
) -> Any:
    fn = getattr(lib, name, None) if lib is not None else None
    if fn is not None:
        fn.argtypes = argtypes
        fn.restype = restype
    return fn


_vp = ctypes.c_void_p
_as = _load(
    "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
)
_sl = _load("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
_cf = _load(
    "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
)
_PSN_P = ctypes.POINTER(_PSN)

_get_window = _bind(
    _as,
    "_AXUIElementGetWindow",
    [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)],
)
_get_psn = _bind(_as, "GetProcessForPID", [ctypes.c_int, _PSN_P])
_set_front = _bind(
    _sl,
    "_SLPSSetFrontProcessWithOptions",
    [_PSN_P, ctypes.c_uint32, ctypes.c_uint32],
)
_post_event = _bind(
    _sl, "SLPSPostEventRecordTo", [_PSN_P, ctypes.POINTER(ctypes.c_uint8)]
)
_connection = _bind(_sl, "SLSMainConnectionID", [])
# (connection, CFArray of window ids, options) -> a query to release
_query = _bind(
    _sl, "SLSWindowQueryWindows", [ctypes.c_int, _vp, ctypes.c_int], _vp
)
# query -> an iterator over its windows, to release
_query_windows = _bind(_sl, "SLSWindowQueryResultCopyWindows", [_vp], _vp)
_advance = _bind(_sl, "SLSWindowIteratorAdvance", [_vp], ctypes.c_bool)
# iterator -> CFArray of the window's four corner radii (not ours to release)
_corner_radii = _bind(_sl, "SLSWindowIteratorGetCornerRadii", [_vp], _vp)
_release = _bind(_cf, "CFRelease", [_vp], None)


def window_id(element: Any) -> int | None:
    if _get_window is None:
        return None
    wid = ctypes.c_uint32()
    err = _get_window(
        ctypes.c_void_p(objc.pyobjc_id(element)), ctypes.byref(wid)
    )
    return wid.value if err == _OK and wid.value else None


def _psn(pid: int) -> _PSN | None:
    if _get_psn is None:
        return None
    psn = _PSN()
    return psn if _get_psn(pid, ctypes.byref(psn)) == _OK else None


def _make_key_window(psn: _PSN, wid: int) -> None:
    """Post the two synthesised event records that make ``wid`` key."""
    buf = (ctypes.c_uint8 * 0xF8)()
    buf[0x04] = 0xF8
    buf[0x3A] = 0x10
    buf[0x3C : 0x3C + 4] = list(wid.to_bytes(4, "little"))
    buf[0x20:0x30] = [0xFF] * 0x10
    for phase in (0x01, 0x02):
        buf[0x08] = phase
        _post_event(ctypes.byref(psn), buf)


def focus_window(pid: int, wid: int) -> bool:
    """Make window ``wid`` of process ``pid`` the front app's key
    window."""
    if _set_front is None or _post_event is None:
        return False
    psn = _psn(pid)
    if (
        psn is None
        or _set_front(ctypes.byref(psn), wid, _CPS_USER_GENERATED) != _OK
    ):
        return False
    _make_key_window(psn, wid)
    return True


def focus_self() -> bool:
    """Make this process the front app without a key window."""
    if _set_front is None:
        return False
    psn = _psn(os.getpid())
    return (
        psn is not None
        and _set_front(ctypes.byref(psn), 0, _CPS_NO_WINDOWS) == _OK
    )


def corner_radius(wid: int) -> float | None:
    """The corner radius of window ``wid`` (its largest, if they differ),
    or None if macOS won't say."""
    fns = (_connection, _query, _query_windows, _advance, _corner_radii)
    if any(fn is None for fn in fns) or _release is None:
        return None
    ids = NSArray.arrayWithObject_(NSNumber.numberWithUnsignedInt_(wid))
    query = _query(_connection(), objc.pyobjc_id(ids), 0)
    if not query:
        return None
    it = _query_windows(query)
    try:
        if not it or not _advance(it):
            return None
        radii = _corner_radii(it)
        if not radii:
            return None
        values = [float(r) for r in objc.objc_object(c_void_p=radii)]
        return max(values) if values else None
    finally:
        if it:
            _release(it)
        _release(query)
