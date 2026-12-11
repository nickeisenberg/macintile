"""Menu bar indicator showing the groups, e.g. ``1 [2] 3  │  (7) 8``."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import objc
from AppKit import (
    NSMenu,
    NSMenuItem,
    NSObject,
    NSStatusBar,
    NSVariableStatusItemLength,
)

log = logging.getLogger(__name__)


class _MenuTarget(NSObject):
    def initWithActions_(self, actions: dict[str, Callable[[], None]]):
        self = objc.super(_MenuTarget, self).init()
        if self is None:
            return None
        self.actions = actions
        return self

    @objc.python_method
    def _run(self, name: str) -> None:
        try:
            self.actions[name]()
        except Exception:
            log.exception("menu action %s failed", name)

    def retile_(self, sender: Any) -> None:
        self._run("retile")

    def reload_(self, sender: Any) -> None:
        self._run("reload")

    def quit_(self, sender: Any) -> None:
        self._run("quit")


class StatusBar:
    def __init__(
        self,
        retile: Callable[[], None],
        reload: Callable[[], None],
        quit: Callable[[], None],
    ) -> None:
        self._target = _MenuTarget.alloc().initWithActions_(
            {"retile": retile, "reload": reload, "quit": quit}
        )
        self.item = NSStatusBar.systemStatusBar().statusItemWithLength_(
            NSVariableStatusItemLength
        )
        menu = NSMenu.alloc().init()
        for title, action in (
            ("Retile", "retile:"),
            ("Reload config", "reload:"),
            ("Quit macintile", "quit:"),
        ):
            mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                title, action, ""
            )
            mi.setTarget_(self._target)
            menu.addItem_(mi)
        self.item.setMenu_(menu)
        self._text = ""

    def set_text(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self.item.button().setTitle_(text)
