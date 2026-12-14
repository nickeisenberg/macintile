"""The output volume, from Core Audio.

pyobjc's Core Audio bindings leave out the property calls, so they are
called through ctypes.
"""

from __future__ import annotations

import ctypes
import struct
from typing import NamedTuple

_ca = ctypes.cdll.LoadLibrary(
    "/System/Library/Frameworks/CoreAudio.framework/CoreAudio"
)


class _Address(ctypes.Structure):
    _fields_ = [
        ("selector", ctypes.c_uint32),
        ("scope", ctypes.c_uint32),
        ("element", ctypes.c_uint32),
    ]


_ca.AudioObjectGetPropertyData.argtypes = [
    ctypes.c_uint32,
    ctypes.POINTER(_Address),
    ctypes.c_uint32,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_uint32),
    ctypes.c_void_p,
]
_ca.AudioObjectGetPropertyData.restype = ctypes.c_int32

SYSTEM = 1  # kAudioObjectSystemObject


def _code(s: str) -> int:
    return struct.unpack(">I", s.encode())[0]


def _get(
    obj: int, selector: str, scope: str, out: ctypes._SimpleCData
) -> bool:
    size = ctypes.c_uint32(ctypes.sizeof(out))
    address = _Address(_code(selector), _code(scope), 0)
    err = _ca.AudioObjectGetPropertyData(
        obj,
        ctypes.byref(address),
        0,
        None,
        ctypes.byref(size),
        ctypes.byref(out),
    )
    return err == 0


class VolumeStatus(NamedTuple):
    percent: float  # 0..1
    muted: bool


def status() -> VolumeStatus | None:
    """The default output's volume; None if it has none to set (some
    HDMI or USB outputs)."""
    device = ctypes.c_uint32()
    if not _get(SYSTEM, "dOut", "glob", device) or not device.value:
        return None
    volume = ctypes.c_float()
    if not _get(device.value, "vmvc", "outp", volume):  # the main volume
        return None
    mute = ctypes.c_uint32()
    muted = _get(device.value, "mute", "outp", mute) and bool(mute.value)
    return VolumeStatus(float(volume.value), muted)
