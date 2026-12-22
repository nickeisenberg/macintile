"""Text from a function of your own, polled."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

from macintile.options import check_number
from macintile.widget.base import (
    Context,
    Piece,
    Widget,
    default_size,
    to_pieces,
)

log = logging.getLogger(__name__)


class GenPollText(Widget):
    """What a function of yours returns, called every `update_interval`.

    `func` runs in a thread of its own, so a slow one (a command, a network
    call) does not hold macintile up; while it runs, the bar keeps showing the
    last result. An error shows "!" (and is logged).

    Args:
        func: Takes nothing and returns what to show: a string, a `Text` (for
            colours: `Text("online", color="#7ec27e")`), a `Picture`, a list
            of them, or None to show nothing.
        update_interval: Seconds between calls.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        func: Callable[[], Any],
        *,
        update_interval: float = 5.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not callable(func):
            raise ValueError(f"GenPollText: func is not callable: {func!r}")
        self.func = func
        check_number(type(self).__name__, "update_interval", update_interval)
        self.update_interval = update_interval
        self.value: Any = None
        self._running = False

    def poll(self) -> None:
        if self._running:  # the last call isn't back yet
            return
        self._running = True
        threading.Thread(
            target=self._run, name=type(self).__name__, daemon=True
        ).start()

    def _run(self) -> None:
        try:
            value = self.func()
            to_pieces(value)  # a wrong type is the function's error
        except Exception:
            log.exception("%s: %r failed", type(self).__name__, self.func)
            value = "!"
        self.value = value
        self._running = False
        self.changed = True

    def pieces(self, ctx: Context) -> list[Piece]:
        return to_pieces(self.value, default_size(self))
