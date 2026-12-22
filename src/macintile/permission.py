"""The Accessibility permission macintile needs.

Whether it is granted, and if not, to whom to grant it.
"""

from __future__ import annotations

import os
import subprocess
import sys

from macintile import paths

ACCESSIBILITY_PANE = (
    "x-apple.systempreferences:com.apple.preference.security"
    "?Privacy_Accessibility"
)


_at_login = False


def take_login_mark() -> None:
    """Note whether the login service started this macintile.

    And take its mark out of the environment: the programs macintile starts
    inherit that, and a macintile run in a terminal opened from a key would
    take itself for the service's.
    """
    global _at_login
    from macintile.native.autostart import AT_LOGIN_ENV

    _at_login = bool(os.environ.pop(AT_LOGIN_ENV, None))


def restart_env() -> dict[str, str]:
    """The environment to restart macintile with: the mark put back."""
    from macintile.native.autostart import AT_LOGIN_ENV

    mark = {AT_LOGIN_ENV: "1"} if _at_login else {}
    return {**os.environ, **mark}


def at_login() -> bool:
    """Whether this macintile was started by the login service."""
    return _at_login


def holder() -> str:
    """Who macOS checks the permission against: the app that started us."""
    if at_login():
        return '"Macintile" (started at login)'
    host = os.environ.get("TERM_PROGRAM") or "the app that launched macintile"
    if host == "tmux":
        return "the terminal app running tmux (e.g. Alacritty, Ghostty)"
    return host


def granted() -> bool:
    from macintile.native import ax

    return ax.is_trusted()


def explain() -> None:
    """Say on stderr that the permission is missing.

    And to whom to grant it.
    """
    print(
        "macintile needs Accessibility access.\n"
        f"  Grant it to: {holder()}\n"
        "  System Settings → Privacy & Security → Accessibility",
        file=sys.stderr,
    )


def ask() -> None:
    """Show macOS's permission prompt and open the settings.

    Always from a terminal, but at login only once, not on every launchd retry.
    """
    from macintile.native import ax

    if at_login():
        marker = paths.permission_asked_file()
        if marker.exists():
            return
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    ax.is_trusted(prompt=True)
    subprocess.run(["open", ACCESSIBILITY_PANE], check=False)
