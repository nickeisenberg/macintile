"""Which group each window was in, kept across a restart of macintile.

macintile quitting writes down every window's group (`save`); the next
macintile reads it once (`load`) and puts each window back. Windows are
named by their app's pid and macOS window id, which stay the same while
the app keeps running, so after a reboot, or an app restarted, nothing
matches and those windows are placed as usual.

A restart in place (`lazy.restart()`) also hands on what was shown and
focused (`Shown`), in the environment, so a quit doesn't: the next start
is a fresh one.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Saved:
    """A window's group, and whether it floated, for the next macintile."""

    group: str
    floating: bool


SHOWN_ENV = "MACINTILE_SHOWN"  # set only for a restart, taken as it starts


@dataclass(frozen=True)
class Shown:
    """What a macintile that restarts itself was showing."""

    groups: list[str | None]  # by screen: the name of the group on it
    current: int  # the current screen
    focused: str | None  # the focused window's key (``key_of``), if any

    def env(self) -> dict[str, str]:
        """The environment variable that hands this to the new macintile."""
        return {SHOWN_ENV: json.dumps(asdict(self))}


def take_shown() -> Shown | None:
    """What the macintile that restarted into this one was showing.

    None if it was started anew. Taken out of the environment, which the
    programs macintile starts inherit.
    """
    text = os.environ.pop(SHOWN_ENV, None)
    if text is None:
        return None
    try:
        d = json.loads(text)
        return Shown(list(d["groups"]), int(d["current"]), d["focused"])
    except (ValueError, TypeError, KeyError) as e:
        log.warning("ignoring %s: %s", SHOWN_ENV, e)
        return None


def key_of(window_key: Any) -> str | None:
    """A window's key as written in the file.

    None for a window without a macOS window id, which can't be matched after a
    restart.
    """
    if isinstance(window_key, tuple) and len(window_key) == 2:
        pid, wid = window_key
        if isinstance(pid, int) and isinstance(wid, int):
            return f"{pid}:{wid}"
    return None


def save(path: Path, windows: dict[str, Saved]) -> None:
    """Write `windows` to `path`, replacing it in one step.

    A quit cut short leaves the old file or the new one, never half of one.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {
                k: {"group": s.group, "floating": s.floating}
                for k, s in windows.items()
            }
        )
    )
    os.replace(tmp, path)


def load(path: Path) -> dict[str, Saved]:
    """Read and delete the file: it is used once.

    A missing or broken file gives nothing.
    """
    try:
        text = path.read_text()
    except FileNotFoundError:
        return {}
    except OSError as e:
        log.warning("could not read %s: %s", path, e)
        return {}
    finally:
        path.unlink(missing_ok=True)
    try:
        return {
            str(k): Saved(str(v["group"]), bool(v["floating"]))
            for k, v in json.loads(text).items()
        }
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        log.warning("ignoring %s: %s", path, e)
        return {}
