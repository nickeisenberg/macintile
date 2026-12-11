"""Only one macintile runs at a time: ``macintile run`` holds a lock file
(``paths.lock_file()``) for its whole life; the OS drops it when the
process ends, however it ends."""

from __future__ import annotations

import fcntl
import os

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


def acquire() -> bool:
    """Hold the lock for the rest of this process; False if another
    macintile holds it."""
    global _held
    _held = _take()
    return _held is not None


def is_running() -> bool:
    """Whether some macintile holds the lock."""
    fd = _take()
    if fd is None:
        return True
    os.close(fd)  # releases it at once
    return False
