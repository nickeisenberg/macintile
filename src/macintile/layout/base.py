"""Layout base class.

Layouts are pure: they keep an ordered model of their windows and turn it into
rectangles. They never touch the OS. Commands (``left``, ``shuffle_up``, ...)
only mutate that model; the window manager re-applies geometry and moves focus
to ``current_window`` afterwards.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Hashable
from typing import TYPE_CHECKING, Any, TypeVar

from macintile import color
from macintile.geometry import Rect

if TYPE_CHECKING:
    from typing_extensions import Self

Win = Hashable
# (window, rect) to show the window there, or (window, None) to hide it.
Placement = tuple[Win, Rect | None]
_L = TypeVar("_L", bound="Layout")


class Layout(ABC):
    """Every layout takes the focused window's border options:
    ``border_width`` (0: none), ``border_focus`` (``"#rrggbb"``; a list
    gives its first colour) and ``border_radius`` (None: each window's
    own, as macOS rounds it; a number: that). It also takes qtile's other
    border options, so a qtile config loads, but does not draw them."""

    _options: dict[str, Any]  # as given, for clone()

    def __new__(cls, *args: Any, **options: Any) -> Self:
        self = super().__new__(cls)
        self._options = options
        return self

    def __init__(
        self,
        *,
        border_width: float,
        border_focus: str | list[str],
        border_radius: float | None,
    ) -> None:
        color.parse(border_focus)  # a bad colour fails the config
        self.border_width = border_width
        self.border_focus = border_focus
        self.border_radius = border_radius

    @property
    def name(self) -> str:
        return type(self).__name__.lower()

    def clone(self: _L) -> _L:
        """A fresh, empty layout with the same options (one per group)."""
        return type(self)(**self._options)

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
