"""Private macOS APIs, called through ctypes: long-stable, and used the same
way by yabai and AeroSpace.

* ``window_id``: an AX element's CGWindowID (``_AXUIElementGetWindow``).
* ``focus_window``: make one specific window key. Asking through AX
  (frontmost + main + raise) is often ignored when it comes from a
  background process, e.g. to focus a window on the other monitor.
* ``focus_self``: make this windowless process the front app.

Each returns a "did it work" value so callers can fall back to public API.
"""

from __future__ import annotations

import ctypes
import os
from typing import Any

import objc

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


_as = _load(
    "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
)
_sl = _load("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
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
