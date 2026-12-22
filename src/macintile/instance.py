"""Only one macintile runs at a time.

`macintile run` holds a lock file (`paths.lock_file()`) for its whole life; the
OS drops it when the process ends, however it ends.

The lock file also says which macintile holds it: its pid, version and
start time, so `macintile service status` can tell when the code on disk
is newer than the running copy.
"""

from __future__ import annotations

import fcntl
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from macintile import paths

_held: int | None = None  # the lock's fd, kept open while we run


def _take() -> int | None:
    """The lock's fd, or None if another macintile holds it."""
    path = paths.lock_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def acquire(version: str = "") -> bool:
    """Hold the lock for the rest of this process.

    And write into it who holds it. False if another macintile holds it.
    """
    global _held
    _held = _take()
    if _held is None:
        return False
    info = {"pid": os.getpid(), "version": version, "started": time.time()}
    os.ftruncate(_held, 0)
    os.pwrite(_held, json.dumps(info).encode(), 0)
    return True


@dataclass
class Running:
    """The macintile running now, as it wrote itself down."""

    pid: int
    version: str
    started: float  # seconds since the epoch


def running() -> Running | None:
    """The macintile holding the lock, if one does and said who it is."""
    if not is_running():
        return None
    try:
        info = json.loads(paths.lock_file().read_text())
        return Running(
            int(info["pid"]), str(info["version"]), float(info["started"])
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None  # an older macintile, which wrote nothing


def code_changed_after(when: float) -> bool:
    """Whether any of macintile's files on disk changed after `when`.

    An edit in a checkout, or an upgrade, that a running copy doesn't have.
    """
    package = Path(__file__).parent
    return any(
        f.stat().st_mtime > when
        for pattern in ("*.py", "*.swift")
        for f in package.rglob(pattern)
    )


def is_running() -> bool:
    """Whether some macintile holds the lock."""
    fd = _take()
    if fd is None:
        return True
    os.close(fd)  # releases it at once
    return False
