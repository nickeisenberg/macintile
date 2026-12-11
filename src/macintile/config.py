"""User-facing config objects, named like qtile's ``libqtile.config``."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any


class Key:
    """A hotkey: ``Key(["mod1", "control"], "h", lazy.layout.left())``.

    Modifiers: ``mod1``/``alt``/``option``, ``mod4``/``cmd``/``super``,
    ``control``/``ctrl``, ``shift``.
    """

    def __init__(
        self,
        modifiers: Sequence[str],
        key: str,
        *commands: Callable[[Any], Any],
        desc: str = "",
    ) -> None:
        self.modifiers = list(modifiers)
        self.key = key
        self.commands = commands
        self.desc = desc

    def __repr__(self) -> str:
        return f"<Key {'+'.join([*self.modifiers, self.key])}>"


@dataclass
class Group:
    """A workspace. ``screen_affinity`` pins it to a monitor (0 = primary)."""

    name: str
    label: str | None = None
    screen_affinity: int | None = None
    layout: str | None = None  # name of the initial layout, e.g. "columns"

    def __post_init__(self) -> None:
        self.name = str(self.name)
        if self.label is None:
            self.label = self.name


@dataclass
class Match:
    """Matches windows, e.g. for ``float_rules``. Strings match exactly,
    compiled regexes with ``search``, ``func`` is called with the window.
    All given fields must match."""

    app: str | re.Pattern[str] | None = None
    bundle_id: str | re.Pattern[str] | None = None
    title: str | re.Pattern[str] | None = None
    func: Callable[[Any], bool] | None = field(default=None, repr=False)

    @staticmethod
    def _cmp(pattern: str | re.Pattern[str] | None, value: str | None) -> bool:
        if pattern is None:
            return True
        if value is None:
            return False
        if isinstance(pattern, re.Pattern):
            return pattern.search(value) is not None
        return pattern == value

    def compare(self, win: Any) -> bool:
        """``win`` has ``app_name``, ``bundle_id`` and ``title``."""
        return (
            self._cmp(self.app, win.app_name)
            and self._cmp(self.bundle_id, win.bundle_id)
            and self._cmp(self.title, win.title)
            and (self.func is None or bool(self.func(win)))
        )
