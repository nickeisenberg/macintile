"""The errors macintile reports to the user: the command line prints
``macintile: error: <message>`` for any of them and exits 1."""

from __future__ import annotations


class MacintileError(Exception):
    """An error with a message meant for the user."""
