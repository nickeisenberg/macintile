"""qtile-style lazy commands.

`lazy.layout.left()` builds a :class:`LazyCall`; nothing runs until the
key is pressed, when the call is resolved against the window manager:

* `lazy.layout`           -> the current group's layout
* `lazy.window`           -> the focused (managed) window
* `lazy.group` / `lazy.group["3"]` -> current group / group "3"
* `lazy.screen` / `lazy.screen[1]` -> current screen / screen 1
* `lazy.<cmd>()`          -> a window manager command (spawn, next_layout,
  reload_config, restart, shutdown, function, focus_screen, ...)
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

SELECTORS = ("layout", "window", "group", "screen")

Selector = tuple[str, Any]


class LazyCall:
    """A command a key or click runs later: `lazy.window.kill()` makes one.

    Called with the window manager, it follows the selectors (`window`,
    `group["2"]`, ...) from it and runs the command on what they reach;
    nothing to run it on, or no such command, does nothing.
    """

    def __init__(
        self,
        selectors: tuple[Selector, ...],
        name: str,
        args: tuple,
        kwargs: dict,
    ) -> None:
        self.selectors = selectors
        self.name = name
        self.args = args
        self.kwargs = kwargs

    def __call__(self, wm: Any) -> Any:
        target = wm
        for sel, key in self.selectors:
            select = getattr(target, "select", None)
            target = select(sel, key) if select else None
            if target is None:
                log.debug("%r: no %s to run on", self, sel)
                return None
        fn = getattr(target, self.name, None)
        if not callable(fn):
            log.warning(
                "%r: %s has no command %r",
                self,
                type(target).__name__,
                self.name,
            )
            return None
        return fn(*self.args, **self.kwargs)

    def __repr__(self) -> str:
        path = "".join(
            f".{s}" if k is None else f".{s}[{k!r}]" for s, k in self.selectors
        )
        return f"lazy{path}.{self.name}()"


class _LazyMethod:
    def __init__(self, selectors: tuple[Selector, ...], name: str) -> None:
        self._selectors = selectors
        self._name = name

    def __call__(self, *args: Any, **kwargs: Any) -> LazyCall:
        return LazyCall(self._selectors, self._name, args, kwargs)


class _LazyGraph:
    """The `lazy` object: each attribute a selector or a command."""

    def __init__(self, selectors: tuple[Selector, ...] = ()) -> None:
        self._selectors = selectors

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        if name in SELECTORS:
            return _LazyGraph((*self._selectors, (name, None)))
        return _LazyMethod(self._selectors, name)

    def __getitem__(self, key: Any) -> _LazyGraph:
        if not self._selectors:
            raise TypeError(
                "lazy[...] needs a selector first, e.g. lazy.group['1']"
            )
        sel, _ = self._selectors[-1]
        return _LazyGraph((*self._selectors[:-1], (sel, key)))


lazy = _LazyGraph()
