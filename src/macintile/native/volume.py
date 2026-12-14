"""The output volume, from Core Audio.

pyobjc's Core Audio bindings leave out the property calls, so they are
called through ctypes.
"""

from __future__ import annotations

import ctypes
import logging
import struct
import subprocess
from typing import NamedTuple

import objc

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
_ca.AudioObjectSetPropertyData.argtypes = [
    ctypes.c_uint32,
    ctypes.POINTER(_Address),
    ctypes.c_uint32,
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_void_p,
]
_ca.AudioObjectSetPropertyData.restype = ctypes.c_int32
_ca.AudioObjectGetPropertyDataSize.argtypes = [
    ctypes.c_uint32,
    ctypes.POINTER(_Address),
    ctypes.c_uint32,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_uint32),
]
_ca.AudioObjectGetPropertyDataSize.restype = ctypes.c_int32

log = logging.getLogger(__name__)

SYSTEM = 1  # kAudioObjectSystemObject
SETTINGS_URL = "x-apple.systempreferences:com.apple.Sound-Settings.extension"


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


def _set(
    obj: int, selector: str, scope: str, value: ctypes._SimpleCData
) -> bool:
    address = _Address(_code(selector), _code(scope), 0)
    err = _ca.AudioObjectSetPropertyData(
        obj,
        ctypes.byref(address),
        0,
        None,
        ctypes.sizeof(value),
        ctypes.byref(value),
    )
    return err == 0


def _size(obj: int, selector: str, scope: str) -> int:
    size = ctypes.c_uint32()
    address = _Address(_code(selector), _code(scope), 0)
    err = _ca.AudioObjectGetPropertyDataSize(
        obj, ctypes.byref(address), 0, None, ctypes.byref(size)
    )
    return size.value if err == 0 else 0


def _default_output() -> int | None:
    device = ctypes.c_uint32()
    if not _get(SYSTEM, "dOut", "glob", device) or not device.value:
        return None
    return device.value


class VolumeStatus(NamedTuple):
    percent: float  # 0..1
    muted: bool


def status() -> VolumeStatus | None:
    """The default output's volume; None if it has none to set (some
    HDMI or USB outputs)."""
    device = _default_output()
    if device is None:
        return None
    volume = ctypes.c_float()
    if not _get(device, "vmvc", "outp", volume):  # the main volume
        return None
    mute = ctypes.c_uint32()
    muted = _get(device, "mute", "outp", mute) and bool(mute.value)
    return VolumeStatus(float(volume.value), muted)


def set_volume(percent: float) -> None:
    """Set the default output's volume (0..1); unmutes it, as the keys do."""
    device = _default_output()
    if device is None:
        return
    value = ctypes.c_float(min(max(percent, 0.0), 1.0))
    if not _set(device, "vmvc", "outp", value):
        log.info("the output's volume can't be set")
    if percent > 0:
        _set(device, "mute", "outp", ctypes.c_uint32(0))


def set_muted(muted: bool) -> None:
    device = _default_output()
    if device is not None:
        _set(device, "mute", "outp", ctypes.c_uint32(int(muted)))


class Output(NamedTuple):
    device: int
    name: str
    current: bool  # the default output


def outputs() -> list[Output]:
    """The devices that play sound, by name; the default one marked."""
    n = _size(SYSTEM, "dev#", "glob") // ctypes.sizeof(ctypes.c_uint32)
    devices = (ctypes.c_uint32 * n)()
    size = ctypes.c_uint32(ctypes.sizeof(devices))
    address = _Address(_code("dev#"), _code("glob"), 0)
    err = _ca.AudioObjectGetPropertyData(
        SYSTEM,
        ctypes.byref(address),
        0,
        None,
        ctypes.byref(size),
        ctypes.byref(devices),
    )
    if err != 0:
        return []
    default = _default_output()
    found = []
    for device in devices:
        if not _size(device, "stm#", "outp"):
            continue  # no output streams: a microphone
        name = ctypes.c_void_p()
        if not _get(device, "lnam", "glob", name) or not name.value:
            continue
        text = str(objc.objc_object(c_void_p=name.value))
        found.append(Output(device, text, device == default))
    return found


def set_output(device: int) -> None:
    if not _set(SYSTEM, "dOut", "glob", ctypes.c_uint32(device)):
        log.info("could not switch the sound output")


def open_settings() -> None:
    subprocess.Popen(["open", SETTINGS_URL])
