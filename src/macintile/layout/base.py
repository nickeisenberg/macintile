"""Layout base class.

Layouts are pure: they keep an ordered model of their windows and turn it into
rectangles. They never touch the OS. Commands (``left``, ``shuffle_up``, ...)
only mutate that model; the window manager re-applies geometry and moves focus
to ``current_window`` afterwards.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Hashable
from typing import Any, ClassVar, TypeVar

from macintile import color
from macintile.geometry import Rect

Win = Hashable
# (window, rect) to show the window there, or (window, None) to hide it.
Placement = tuple[Win, Rect | None]
_L = TypeVar("_L", bound="Layout")

# qtile options we accept so qtile-style configs load, but cannot render yet.
_UNRENDERED = {
    "border_normal",
    "border_focus_stack",
    "border_normal_stack",
    "single_border_width",
    "border_on_single",
}


class Layout(ABC):
    defaults: ClassVar[dict[str, Any]] = {
        "margin": 0,
        # the focused window's border, drawn over its edge (0: none)
        "border_width": 0,
        "border_focus": "#881111",
        # its corners; macOS windows are rounded, by an amount each app
        # chooses
        "border_radius": 10,
    }

    border_width: float
    border_focus: str | list[str]
    border_radius: float

    def __init__(self, **config: Any) -> None:
        self._config = dict(config)
        opts: dict[str, Any] = {}
        for cls in reversed(type(self).__mro__):
            opts.update(cls.__dict__.get("defaults", {}))
        unknown = set(config) - set(opts) - _UNRENDERED
        if unknown:
            raise TypeError(
                f"{type(self).__name__}: unknown option(s) {sorted(unknown)}"
            )
        opts.update({k: v for k, v in config.items() if k in opts})
        for k, v in opts.items():
            setattr(self, k, v)
        color.parse(self.border_focus)  # a bad colour fails the config

    @property
    def name(self) -> str:
        return type(self).__name__.lower()

    def clone(self: _L) -> _L:
        """A fresh, empty layout with the same options (one per group)."""
        return type(self)(**self._config)

    @abstractmethod
    def add_client(self, client: Win) -> None: ...

    @abstractmethod
    def remove(self, client: Win) -> Win | None:
        """Remove a window; return the window that should get focus next."""

    @abstractmethod
    def focus(self, client: Win) -> None:
        """The OS focused ``client``; make it the layout's current window."""

    @abstractmethod
    def get_windows(self) -> list[Win]: ...

    @property
    @abstractmethod
    def current_window(self) -> Win | None: ...

    @abstractmethod
    def arrange(self, rect: Rect) -> list[Placement]: ...

    def __contains__(self, client: Win) -> bool:
        return client in self.get_windows()

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {len(self.get_windows())} windows>"
