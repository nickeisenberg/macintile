"""Where macintile keeps things, after the XDG base directory spec.

The config under $XDG_CONFIG_HOME (~/.config), logs and run-time state under
$XDG_STATE_HOME (~/.local/state).
"""

from __future__ import annotations

import os
from pathlib import Path


def _xdg(var: str, default: str) -> Path:
    return Path(os.environ.get(var) or os.path.expanduser(default))


def config_file() -> Path:
    return _xdg("XDG_CONFIG_HOME", "~/.config") / "macintile" / "config.py"


_config_dir: Path | None = None


def set_config_dir(directory: Path | None) -> None:
    """The folder of the config being loaded (None: the default one)."""
    global _config_dir
    _config_dir = directory


def config_dir() -> Path:
    """The folder of the config being loaded, else the default config's."""
    return _config_dir if _config_dir is not None else config_file().parent


def resolve(path: str | os.PathLike[str]) -> str:
    """A path from the config, absolute.

    `~` expanded, a relative one from the config's folder (not from wherever
    macintile was started).
    """
    p = os.path.expanduser(os.fspath(path))
    return os.path.normpath(os.path.join(config_dir(), p))


def state_dir() -> Path:
    return _xdg("XDG_STATE_HOME", "~/.local/state") / "macintile"


def log_file() -> Path:
    return state_dir() / "macintile.log"


def lock_file() -> Path:
    """Held while macintile runs, so only one runs at a time."""
    return state_dir() / "macintile.lock"


def permission_asked_file() -> Path:
    """Exists once the login macintile has asked for Accessibility."""
    return state_dir() / "permission-asked"


def saved_groups_file() -> Path:
    """Each window's group, saved when macintile quits.

    Read, then deleted, when it starts again.
    """
    return state_dir() / "groups.json"


def launch_command_file() -> Path:
    """The command Macintile.app's launcher runs, one argument per line."""
    return state_dir() / "command"
