"""Logging: to the terminal, and for ``macintile run`` to a log file, so
there is something to read when it runs without a terminal (at login).

The file follows the XDG base directory spec, which puts logs under the
state directory: ``$XDG_STATE_HOME/macintile/macintile.log``, by default
``~/.local/state/macintile/macintile.log``.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
MAX_BYTES = 1_000_000
BACKUPS = 3  # macintile.log.1 ... .3


def default_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser(
        "~/.local/state"
    )
    return Path(base) / "macintile" / "macintile.log"


def setup(verbose: bool, file: Path | None = None) -> None:
    """Log at DEBUG with ``verbose``, else INFO, to the terminal and, if
    given, to ``file`` (rotated at 1 MB, 3 kept)."""
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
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
