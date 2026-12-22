"""Logging.

To the terminal, and for `macintile run` to a log file, so there is something
to read when it runs without a terminal (at login).

The file is `paths.log_file()`: `~/.local/state/macintile/macintile.log`
by default (the XDG spec puts logs under the state directory).
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
MAX_BYTES = 1_000_000
BACKUPS = 3  # macintile.log.1 ... .3


def setup(verbose: bool, file: Path | None = None) -> None:
    """Log to a file and to the terminal.

    Without a terminal (at login) only to the file, so its lines aren't
    written twice.

    Args:
        verbose: Log at DEBUG, else INFO.
        file: The log file, rotated at 1 MB, 3 kept.
    """
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    if file is None or sys.stderr.isatty():
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter(FORMAT, datefmt="%H:%M:%S"))
        root.addHandler(console)
    if file is not None:
        file.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            file, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter(FORMAT))
        root.addHandler(handler)
