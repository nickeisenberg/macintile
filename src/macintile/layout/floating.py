"""Floating layout: windows stay wherever they are."""

from __future__ import annotations

from typing import Any, ClassVar

from macintile.geometry import Rect
from macintile.layout.base import Layout, Placement, Win


class Floating(Layout):
    defaults: ClassVar[dict[str, Any]] = {
        "border_width": 1,
        "border_focus": "#0000ff",
    }

    def __init__(self, **config) -> None:
        super().__init__(**config)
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
