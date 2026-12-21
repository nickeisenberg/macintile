"""macOS notifications, for what the user should see at once and not only
in the log. Shown by ``osascript``: macOS lets only an app bundle post its
own, and Python isn't one."""

from __future__ import annotations

import logging
import subprocess

log = logging.getLogger(__name__)

# the texts are arguments, not part of the script: nothing to escape
_SCRIPT = (
    "on run argv",
    "display notification (item 2 of argv) with title (item 1 of argv)",
    "end run",
)


def notify(title: str, text: str) -> None:
    """Show a notification, without waiting for it."""
    script = [arg for line in _SCRIPT for arg in ("-e", line)]
    try:
        subprocess.Popen(
            ["/usr/bin/osascript", *script, title, text],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        log.exception("could not show a notification")
