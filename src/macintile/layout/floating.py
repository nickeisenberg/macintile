"""Floating layout: windows stay wherever they are."""

from __future__ import annotations

from macintile.geometry import Rect
from macintile.layout.base import Layout, Placement, Win


class Floating(Layout):
    """Windows stay where they are put, as qtile's `Floating`.

    Its border options also give floating windows' border in any group with a
    Floating layout.

    Args:
        border_width: The focused window's border width in points. 0: none.
        border_focus: The focused window's border colour, `"#rrggbb"`; a list
            gives its first colour.
        border_radius: How round the border's corners are. None: each
            window's own, as macOS rounds it.
        border_normal: Accepted so a qtile config loads; not drawn.
        border_focus_stack: Accepted so a qtile config loads; not drawn.
        border_normal_stack: Accepted so a qtile config loads; not drawn.
        single_border_width: Accepted so a qtile config loads; not drawn.
        border_on_single: Accepted so a qtile config loads; not drawn.
    """

    def __init__(
        self,
        *,
        border_width: float = 1,
        border_focus: str | list[str] = "#0000ff",
        border_radius: float | None = None,
        # qtile's, accepted so a qtile config loads, but not drawn
        border_normal: str | list[str] | None = None,
        border_focus_stack: str | list[str] | None = None,
        border_normal_stack: str | list[str] | None = None,
        single_border_width: float | None = None,
        border_on_single: bool | None = None,
    ) -> None:
        super().__init__(
            border_width=border_width,
            border_focus=border_focus,
            border_radius=border_radius,
        )
        self.clients: list[Win] = []
        self._current: Win | None = None

    @property
    def current_window(self) -> Win | None:
        return self._current

    def get_windows(self) -> list[Win]:
        return list(self.clients)

    def add_client(self, client: Win) -> None:
        self.clients.append(client)
        self._current = client

    def remove(self, client: Win) -> Win | None:
        self.clients.remove(client)
        if self._current is client:
            self._current = self.clients[-1] if self.clients else None
        return self._current

    def focus(self, client: Win) -> None:
        self._current = client

    def arrange(self, rect: Rect) -> list[Placement]:
        return []
