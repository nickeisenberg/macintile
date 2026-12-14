"""The battery, from IOKit's power sources.

pyobjc has no bindings for IOKit's power source calls (``IOPS...``), so
they are called through ctypes; what they return are Core Foundation
objects, which ``objc_object`` makes Python-usable.
"""

from __future__ import annotations

import ctypes
from typing import Any, NamedTuple

import objc

_iokit = ctypes.cdll.LoadLibrary(
    "/System/Library/Frameworks/IOKit.framework/IOKit"
)
_cf = ctypes.cdll.LoadLibrary(
    "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
)
_iokit.IOPSCopyPowerSourcesInfo.restype = ctypes.c_void_p
_iokit.IOPSCopyPowerSourcesList.restype = ctypes.c_void_p
_iokit.IOPSCopyPowerSourcesList.argtypes = [ctypes.c_void_p]
_iokit.IOPSGetPowerSourceDescription.restype = ctypes.c_void_p
_iokit.IOPSGetPowerSourceDescription.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
]
_cf.CFRelease.argtypes = [ctypes.c_void_p]


class BatteryStatus(NamedTuple):
    percent: float  # 0..1
    charging: bool
    charged: bool  # full (on power, not charging)
    on_power: bool  # plugged in
    minutes: int  # to empty (on battery) or to full (charging); -1: unknown


def _minutes(value: Any) -> int:
    return int(value) if value is not None and int(value) >= 0 else -1


def status() -> BatteryStatus | None:
    """The internal battery's state; None if there is none (a desktop
    Mac)."""
    blob = _iokit.IOPSCopyPowerSourcesInfo()
    if not blob:
        return None
    sources = _iokit.IOPSCopyPowerSourcesList(blob)
    try:
        if not sources:
            return None
        for source in objc.objc_object(c_void_p=sources):
            ptr = _iokit.IOPSGetPowerSourceDescription(
                blob, objc.pyobjc_id(source)
            )
            if not ptr:
                continue
            d: Any = objc.objc_object(c_void_p=ptr)
            if d.get("Type") != "InternalBattery" or not d.get("Is Present"):
                continue
            top = d.get("Max Capacity") or 100
            charging = bool(d.get("Is Charging"))
            return BatteryStatus(
                percent=(d.get("Current Capacity") or 0) / top,
                charging=charging,
                charged=bool(d.get("Is Charged")),
                on_power=d.get("Power Source State") == "AC Power",
                minutes=_minutes(
                    d.get(
                        "Time to Full Charge" if charging else "Time to Empty"
                    )
                ),
            )
        return None
    finally:
        if sources:
            _cf.CFRelease(sources)
        _cf.CFRelease(blob)
