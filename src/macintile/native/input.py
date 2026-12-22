"""Keyboard and mouse input.

Global hotkeys through a CGEventTap (bound keys are swallowed so they don't
also reach the focused app; clicks are only reported), and whether the user
just switched focus themselves.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import Quartz
from PyObjCTools import AppHelper

from macintile.keys import MOD_MASK

log = logging.getLogger(__name__)

Keymap = dict[tuple[int, int], Any]


class HotkeyTap:
    """The configured keys, caught before the focused app sees them.

    Bound keys are swallowed; clicks are only reported.

    Args:
        keymap: The keys, by (keycode, modifier mask).
        on_key: Called with a bound key's binding.
        on_click: Called with each click's point.
    """

    def __init__(
        self,
        keymap: Keymap,
        on_key: Callable[[Any], None],
        on_click: Callable[[float, float], None],
    ) -> None:
        self.keymap = keymap
        self.on_key = on_key
        self.on_click = on_click  # a left click at (x, y); passed on
        self._tap: Any = None
        self._source: Any = None

    def start(self) -> bool:
        """Start catching keys.

        Returns:
            False when macOS refused the event tap (no permission).
        """
        self._tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            Quartz.kCGEventTapOptionDefault,
            1 << Quartz.kCGEventKeyDown | 1 << Quartz.kCGEventLeftMouseDown,
            self._callback,
            None,
        )
        if self._tap is None:
            return False
        self._source = Quartz.CFMachPortCreateRunLoopSource(None, self._tap, 0)
        Quartz.CFRunLoopAddSource(
            Quartz.CFRunLoopGetMain(),
            self._source,
            Quartz.kCFRunLoopCommonModes,
        )
        Quartz.CGEventTapEnable(self._tap, True)
        return True

    def stop(self) -> None:
        """Stop catching keys."""
        if self._tap is not None:
            Quartz.CGEventTapEnable(self._tap, False)
            Quartz.CFRunLoopRemoveSource(
                Quartz.CFRunLoopGetMain(),
                self._source,
                Quartz.kCFRunLoopCommonModes,
            )
            self._tap = self._source = None

    def _callback(
        self, proxy: Any, type_: int, event: Any, refcon: Any
    ) -> Any:
        if type_ in (
            Quartz.kCGEventTapDisabledByTimeout,
            Quartz.kCGEventTapDisabledByUserInput,
        ):
            log.warning("event tap was disabled by macOS; re-enabling")
            Quartz.CGEventTapEnable(self._tap, True)
            return event
        if type_ == Quartz.kCGEventLeftMouseDown:
            where = Quartz.CGEventGetLocation(event)
            AppHelper.callAfter(self.on_click, where.x, where.y)
            return event
        try:
            code = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGKeyboardEventKeycode
            )
            flags = Quartz.CGEventGetFlags(event) & MOD_MASK
            key = self.keymap.get((code, flags))
        except Exception:
            log.exception("error in event tap")
            return event
        if key is None:
            return event
        # Work outside the tap callback: macOS disables a slow tap.
        AppHelper.callAfter(self.on_key, key)
        return None


def mouse_down() -> bool:
    """Whether the left mouse button is held (a window drag goes on)."""
    return bool(
        Quartz.CGEventSourceButtonState(
            Quartz.kCGEventSourceStateHIDSystemState, Quartz.kCGMouseButtonLeft
        )
    )


def user_switched_focus(within: float = 1.0) -> bool:
    """Whether a focus change was likely the user's doing.

    A mouse click lately, or cmd held (cmd-tab).

    Args:
        within: How many seconds back a click counts.
    """
    state = Quartz.kCGEventSourceStateHIDSystemState
    for kind in (Quartz.kCGEventLeftMouseDown, Quartz.kCGEventRightMouseDown):
        if Quartz.CGEventSourceSecondsSinceLastEventType(state, kind) < within:
            return True
    flags = Quartz.CGEventSourceFlagsState(state)
    return bool(flags & Quartz.kCGEventFlagMaskCommand)
