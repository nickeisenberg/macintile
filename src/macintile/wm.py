"""The window manager: state, event handling and commands."""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import time
from typing import Any, Callable

import ApplicationServices as AS
import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSApplicationActivationPolicyRegular,
    NSObject,
    NSWorkspace,
)
from PyObjCTools import AppHelper, MachSignals

from . import ax, confreader
from .confreader import Config, ConfigError
from .events import AppObserver, observe_workspace
from .geometry import Rect, hide_position
from .group import Group
from .hotkeys import HotkeyTap
from .screen import Screen
from .statusbar import StatusBar
from .window import Window

log = logging.getLogger(__name__)

RECONCILE_DELAY = 0.1  # let new windows settle (subrole, size) before classifying
FOCUS_DELAY = 0.02
APP_RETRIES = 20  # x 0.25s: apps that are still launching reject AX observers
APP_SCAN_INTERVAL = 2.0  # seconds; catches apps NSWorkspace never announced
REFOCUS_AFTER_CLOSE = 1.0  # seconds


class _AppState:
    def __init__(self, app: ax.AXApp, observer: AppObserver) -> None:
        self.app = app
        self.observer = observer
        self.watched: set[Any] = set()


class _AppDelegate(NSObject):
    def initWithCallback_(self, cb: Callable[[], None]):
        self = objc.super(_AppDelegate, self).init()
        if self is None:
            return None
        self.cb = cb
        return self

    def applicationWillTerminate_(self, note: Any) -> None:
        self.cb()


class WindowManager:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.keymap = confreader.build_keymap(config.keys)
        self.groups = [Group(self, spec, config.layouts) for spec in config.groups]
        self.groups_map = {g.name: g for g in self.groups}
        self.screens: list[Screen] = []
        self._current_screen = 0
        self.focused: Window | None = None
        self.apps: dict[int, _AppState] = {}
        self.windows: dict[Any, Window] = {}
        self._adding: set[int] = set()  # pids with an add/retry in flight
        self._ignored: set[int] = set()  # pids that never accepted an AX observer

        self._pending_pids: set[int] = set()
        self._reconcile_scheduled = False
        self._focus_scheduled = False
        self._last_close = 0.0
        # Screen we focused while it shows an empty group (see focus_group).
        self._sticky_screen: int | None = None
        self._restored = False
        self._hotkeys: HotkeyTap | None = None
        self._status: StatusBar | None = None
        self._ws_observer: Any = None
        self._delegate: Any = None

    # ======================================================================
    # qtile-like API (used by lazy commands and user functions)
    # ======================================================================

    @property
    def current_screen(self) -> Screen:
        return self.screens[self._current_screen]

    @property
    def current_group(self) -> Group:
        group = self.current_screen.group
        assert group is not None
        return group

    @property
    def current_layout(self):
        return self.current_group.layout

    @property
    def current_window(self) -> Window | None:
        w = self.focused
        if w is not None and w.group is not None and w.group.screen is not None:
            return w
        return None

    def select(self, sel: str, key: Any) -> Any:
        if sel == "layout":
            return self.current_layout if key is None else self.current_group.layouts[key]
        if sel == "window":
            return self.current_window
        if sel == "group":
            return self.current_group if key is None else self.groups_map.get(str(key))
        if sel == "screen":
            if key is None:
                return self.current_screen
            return self.screens[key] if 0 <= key < len(self.screens) else None
        return None

    def spawn(self, cmd: str | list[str]) -> None:
        subprocess.Popen(
            cmd,
            shell=isinstance(cmd, str),
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def function(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        return fn(self, *args, **kwargs)

    def next_layout(self) -> None:
        self.current_group.next_layout()

    def prev_layout(self) -> None:
        self.current_group.prev_layout()

    def focus_screen(self, index: int) -> None:
        if 0 <= index < len(self.screens):
            self._current_screen = index
            group = self.screens[index].group
            if group is not None:
                self.focus_group(group)
            self.update_status()

    def next_screen(self) -> None:
        self.focus_screen((self._current_screen + 1) % len(self.screens))

    def prev_screen(self) -> None:
        self.focus_screen((self._current_screen - 1) % len(self.screens))

    def reload_config(self) -> None:
        try:
            new = confreader.load(self.config.path)
        except ConfigError as e:
            log.error("config reload failed, keeping the old one: %s", e)
            return
        self.config.keys = new.keys
        self.config.float_rules = new.float_rules
        self.keymap = confreader.build_keymap(new.keys)
        if self._hotkeys is not None:
            self._hotkeys.keymap = self.keymap
        log.info("reloaded keys and float rules (restart to apply group/layout changes)")

    def shutdown(self) -> None:
        log.info("shutting down")
        self.restore_all()
        NSApplication.sharedApplication().terminate_(None)

    def retile(self) -> None:
        for app in list(self.apps):
            self.reconcile(app)
        self.relayout()
        self.update_status()

    def cycle_group(self, screen: Screen, step: int) -> None:
        candidates = [g for g in self.groups if self._home_screen(g) is screen]
        if screen.group not in candidates or len(candidates) < 2:
            return
        idx = candidates.index(screen.group)
        self.show_group(candidates[(idx + step) % len(candidates)], screen)

    # ======================================================================
    # lifecycle
    # ======================================================================

    def run(self) -> None:
        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
        self._delegate = _AppDelegate.alloc().initWithCallback_(self.restore_all)
        app.setDelegate_(self._delegate)

        self._setup_screens()
        self._status = StatusBar(
            retile=self.retile, reload=self.reload_config, quit=self.shutdown
        )
        self._ws_observer = observe_workspace(
            launched=self._on_app_launched,
            terminated=self._on_app_terminated,
            activated=self._on_app_activated,
            screens_changed=self._on_screens_changed,
        )
        for running in NSWorkspace.sharedWorkspace().runningApplications():
            self._add_app(running, initial=True)
        self.relayout()
        self.sync_focus(follow=False)

        self._hotkeys = HotkeyTap(self.keymap, self._on_key)
        if not self._hotkeys.start():
            raise RuntimeError("could not create the keyboard event tap (Accessibility permission?)")
        self.update_status()
        AppHelper.callLater(APP_SCAN_INTERVAL, self._scan_apps)
        log.info(
            "macintile running: %d screen(s), %d window(s)", len(self.screens), len(self.windows)
        )

        # AppHelper only installs its own SIGINT handler when it creates NSApp,
        # which we already did, so handle ctrl-c / SIGTERM ourselves.
        for sig in (signal.SIGINT, signal.SIGTERM):
            MachSignals.signal(sig, lambda _sig: self.shutdown())
        try:
            AppHelper.runEventLoop()
        finally:
            self.restore_all()

    def restore_all(self) -> None:
        """Bring every parked window back on screen (on quit)."""
        if self._restored:
            return
        self._restored = True
        if self._hotkeys is not None:
            self._hotkeys.stop()
        for win in list(self.windows.values()):
            if win.hidden and win.group is not None:
                try:
                    self.restore_window(win, self._home_screen(win.group))
                except Exception:
                    log.exception("could not restore %r", win)
        log.info("restored windows; bye")

    # ======================================================================
    # screens
    # ======================================================================

    def _setup_screens(self) -> None:
        rects = ax.screen_rects()
        old = self.screens
        self.screens = [Screen(self, i, r, f) for i, (r, f) in enumerate(rects)]
        previous = [s.group for s in old]
        shown: set[Group] = set()
        for s in self.screens:
            g = previous[s.index] if s.index < len(previous) else None
            if g is None or g in shown:
                g = self._first_unshown_group(s, shown)
            if g is not None:
                s.group = g
                shown.add(g)
        for g in self.groups:
            g.screen = None
        for s in self.screens:
            if s.group is not None:
                s.group.screen = s
        self._current_screen = min(self._current_screen, len(self.screens) - 1)

    def _first_unshown_group(self, screen: Screen, shown: set[Group]) -> Group | None:
        for g in self.groups:
            if g not in shown and self._home_screen(g) is screen:
                return g
        for g in self.groups:
            if g not in shown:
                return g
        return None

    def _home_screen(self, group: Group) -> Screen:
        """The screen a group belongs on: its affinity if that display exists."""
        aff = group.screen_affinity
        if aff is not None and 0 <= aff < len(self.screens):
            return self.screens[aff]
        return self.screens[0]

    def _target_screen(self, group: Group) -> Screen:
        if group.screen_affinity is not None and 0 <= group.screen_affinity < len(self.screens):
            return self.screens[group.screen_affinity]
        return self.current_screen

    def _on_screens_changed(self) -> None:
        log.info("display configuration changed")
        self._setup_screens()
        for g in self.groups:
            if g.screen is None:
                for win in g.windows:
                    self.hide_window(win, self._home_screen(g), force=True)
        self.relayout()
        self.update_status()

    # ======================================================================
    # apps and windows
    # ======================================================================

    def _on_app_launched(self, running: Any) -> None:
        self._add_app(running)

    def _on_app_activated(self, running: Any) -> None:
        # Bare executables (e.g. a non-bundled alacritty) often never get a
        # launch notification; pick them up when they first come to the front.
        if running.processIdentifier() not in self.apps:
            self._add_app(running)
        self._schedule_focus_sync()

    def _scan_apps(self) -> None:
        try:
            for running in NSWorkspace.sharedWorkspace().runningApplications():
                if running.processIdentifier() not in self.apps:
                    self._add_app(running)
        except Exception:
            log.exception("app scan failed")
        finally:
            if not self._restored:
                AppHelper.callLater(APP_SCAN_INTERVAL, self._scan_apps)

    def _on_app_terminated(self, running: Any) -> None:
        pid = running.processIdentifier()
        self._ignored.discard(pid)  # pids get reused
        state = self.apps.pop(pid, None)
        if state is None:
            return
        state.observer.close()
        touched = set()
        for key, win in list(self.windows.items()):
            if win.ax.app.pid == pid:
                touched.add(win.group)
                self._forget(key, win)
        self._after_windows_changed(touched, closed=True)

    def _add_app(self, running: Any, initial: bool = False) -> None:
        # Checked every time: bare executables can turn into regular apps late.
        if running.activationPolicy() != NSApplicationActivationPolicyRegular:
            return
        pid = running.processIdentifier()
        if pid == os.getpid() or pid in self.apps or pid in self._adding or pid in self._ignored:
            return
        self._adding.add(pid)
        self._try_add_app(running, initial, 0)

    def _try_add_app(self, running: Any, initial: bool, attempt: int) -> None:
        pid = running.processIdentifier()
        app = ax.AXApp(pid, running.localizedName(), running.bundleIdentifier())
        try:
            observer = AppObserver(pid, app.element, self._on_ax_event)
        except OSError as e:
            log.debug("%s", e)
            self._adding.discard(pid)
            self._ignored.add(pid)
            return
        if not observer.watch_app():
            observer.close()
            if attempt < APP_RETRIES and not running.isTerminated():
                AppHelper.callLater(0.25, self._try_add_app, running, initial, attempt + 1)
            else:
                log.debug("giving up on %s", app)
                self._adding.discard(pid)
                self._ignored.add(pid)
            return
        self._adding.discard(pid)
        self.apps[pid] = _AppState(app, observer)
        log.debug("watching %s", app)
        touched = self.reconcile(pid, initial=initial)
        if not initial:
            self._after_windows_changed(touched)

    def _classify(self, w: ax.AXWindow) -> str | None:
        """'tile', 'float', or None (don't manage)."""
        if w.role != AS.kAXWindowRole or w.minimized or w.fullscreen:
            return None
        subrole = w.subrole
        if subrole == AS.kAXStandardWindowSubrole:
            title = w.title
            for rule in self.config.float_rules:
                if rule.compare(w.app.name, w.app.bundle_id, title):
                    return "float"
                if rule.func is not None and rule.func(w):
                    return "float"
            return "tile" if w.resizable else "float"
        if subrole in (AS.kAXDialogSubrole, AS.kAXFloatingWindowSubrole, AS.kAXSystemDialogSubrole):
            return "float"
        return None

    def reconcile(self, pid: int, initial: bool = False) -> set[Group]:
        """Sync our windows for one app with what AX reports. Returns touched groups."""
        state = self.apps.get(pid)
        if state is None:
            return set()
        touched: set[Group] = set()
        present: set[Any] = set()
        for el in state.app.window_elements():
            w = ax.AXWindow(el, state.app)
            key = w.key
            win = self.windows.get(key)
            if win is not None:
                if not w.minimized:
                    present.add(key)
                continue
            kind = self._classify(w)
            if kind is None:
                continue
            win = Window(w, self)
            self.windows[key] = win
            present.add(key)
            if key not in state.watched:
                state.observer.watch_window(el)
                state.watched.add(key)
            group = self._group_for_new_window(win, initial)
            group.add(win, floating=kind == "float")
            touched.add(group)
            log.debug("managing %r in group %s (%s)", win, group.name, kind)
        for key, win in list(self.windows.items()):
            if win.ax.app.pid == pid and key not in present:
                touched.add(win.group)
                self._forget(key, win)
        touched.discard(None)  # type: ignore[arg-type]
        return touched

    def _forget(self, key: Any, win: Window) -> None:
        log.debug("forgetting %r", win)
        if win.group is not None:
            win.group.remove(win)
        self.windows.pop(key, None)
        state = self.apps.get(win.ax.app.pid)
        if state is not None:
            state.watched.discard(key)
        if self.focused is win:
            self.focused = None

    def _group_for_new_window(self, win: Window, initial: bool) -> Group:
        if initial and len(self.screens) > 1:
            frame = win.ax.frame()
            if frame is not None:
                cx, cy = frame.center
                for s in self.screens:
                    if s.frame.contains_point(cx, cy) and s.group is not None:
                        return s.group
        return self.current_group

    def _after_windows_changed(self, groups: set[Group], closed: bool = False) -> None:
        for g in groups:
            if g is not None and g.screen is not None:
                g.layout_all()
        if closed:
            self._last_close = time.monotonic()
        self.update_status()
        self._schedule_focus_sync()

    # ======================================================================
    # events
    # ======================================================================

    def _on_ax_event(self, pid: int, element: Any, notification: str) -> None:
        if notification == AS.kAXFocusedWindowChangedNotification:
            self._schedule_focus_sync()
            return
        if notification == AS.kAXUIElementDestroyedNotification:
            self._last_close = time.monotonic()
        self._pending_pids.add(pid)
        if not self._reconcile_scheduled:
            self._reconcile_scheduled = True
            AppHelper.callLater(RECONCILE_DELAY, self._run_reconcile)

    def _run_reconcile(self) -> None:
        self._reconcile_scheduled = False
        pids, self._pending_pids = self._pending_pids, set()
        focused_before = self.focused
        touched: set[Group] = set()
        for pid in pids:
            try:
                touched |= self.reconcile(pid)
            except Exception:
                log.exception("reconcile failed for pid %s", pid)
        lost_focus = focused_before is not None and focused_before.group is None
        self._after_windows_changed(touched, closed=lost_focus)
        if lost_focus:
            # The focused window closed: like qtile, focus the next one in the group.
            self.focus_group(self.current_group)

    def _schedule_focus_sync(self) -> None:
        if not self._focus_scheduled:
            self._focus_scheduled = True
            AppHelper.callLater(FOCUS_DELAY, self._run_focus_sync)

    def _run_focus_sync(self) -> None:
        self._focus_scheduled = False
        try:
            self.sync_focus(follow=True)
        except Exception:
            log.exception("focus sync failed")

    def _focused_os_window(self) -> Window | None:
        pid = ax.focused_app_pid()
        state = self.apps.get(pid) if pid is not None else None
        if state is None:
            return None
        el = state.app.focused_window_element()
        if el is None:
            return None
        return self.windows.get(ax.AXWindow(el, state.app).key)

    def sync_focus(self, follow: bool) -> None:
        """Update our idea of focus from the OS.

        ``follow``: if the OS focused a window in a hidden group (cmd-tab, a
        dock click, ...), switch to that group. Right after a window closes the
        OS often focuses another window of the same app wherever it is; then
        we refocus the current group instead.
        """
        win = self._focused_os_window()
        if self._sticky_screen is not None:
            on_sticky = (
                win is not None
                and win.group is not None
                and win.group.screen is not None
                and win.group.screen.index == self._sticky_screen
            )
            if on_sticky or ax.user_switched_focus():
                self._sticky_screen = None
            else:
                # macOS moved focus by itself (e.g. an app quit and the last
                # used app was re-activated): keep the empty screen focused.
                self.focused = None
                if win is not None and follow:
                    log.debug("focus: ignoring OS focus on %r; empty screen keeps it", win)
                    ax.focus_self()
                return
        if win is None or win.group is None:
            self.focused = None
            return
        group = win.group
        if group.screen is None:
            if not follow:
                self.focused = None
                return
            if time.monotonic() - self._last_close < REFOCUS_AFTER_CLOSE:
                self.focused = None
                self.focus_group(self.current_group)
                return
            self.show_group(group, focus=False)
        self.focused = win
        if group.screen is not None:
            self._current_screen = group.screen.index
        group.focus(win)
        self.update_status()

    def _on_key(self, key: Any) -> None:
        log.debug("key %r", key)
        try:
            self.sync_focus(follow=False)
            group = self.current_group
            before = group.layout.current_window
            for cmd in key.commands:
                cmd(self)
            if self.current_group is group:
                after = group.layout.current_window
                if after is not None and after is not before:
                    self.focus_window(after)
            self.relayout()
            self.update_status()
        except Exception:
            log.exception("error running %r", key)

    # ======================================================================
    # geometry primitives (used by Group)
    # ======================================================================

    def place_window(self, win: Window, rect: Rect) -> None:
        win.ax.set_frame(rect)
        win.hidden = False

    def hide_window(self, win: Window, screen: Screen, force: bool = False) -> None:
        if win.hidden and not force:
            return
        frame = win.ax.frame()
        if frame is None:
            return
        if not win.hidden:
            win.saved_rect = frame
        others = [s.frame for s in self.screens if s is not screen]
        x, y = hide_position(screen.frame, (frame.w, frame.h), others)
        win.ax.move(x, y)
        win.hidden = True

    def restore_window(self, win: Window, screen: Screen) -> None:
        r = win.saved_rect
        if r is None or not screen.rect.contains_point(*r.center):
            r = screen.rect.centered(0.6, 0.7)
        win.ax.set_frame(r)
        win.hidden = False

    def raise_window(self, win: Window) -> None:
        win.ax.raise_()

    def relayout(self) -> None:
        for s in self.screens:
            if s.group is not None:
                s.group.layout_all()

    # ======================================================================
    # commands
    # ======================================================================

    def focus_window(self, win: Window | None) -> None:
        if win is None or win.group is None:
            log.debug("focus: nothing to focus")
            return
        log.debug("focus %r (group %s)", win, win.group.name)
        self._sticky_screen = None
        win.ax.focus()
        self.focused = win
        win.group.focus(win)
        if win.group.screen is not None:
            self._current_screen = win.group.screen.index

    def focus_group(self, group: Group) -> None:
        """Focus the group's window; for an empty group, take keyboard focus
        away from the other screen's window, like clicking the empty desktop."""
        win = group.current_window
        if win is not None:
            self.focus_window(win)
            return
        log.debug("focus: group %s is empty; focusing macintile itself", group.name)
        self.focused = None
        if group.screen is not None:
            self._current_screen = group.screen.index
            self._sticky_screen = group.screen.index
        ax.focus_self()

    def show_group(self, group: Group, screen: Screen | None = None, focus: bool = True) -> None:
        target = screen or self._target_screen(group)
        if group.screen is not target:
            old = target.group
            if group.screen is not None:
                # visible on another screen: swap the two screens' groups
                other = group.screen
                other.group = old
                if old is not None:
                    old.screen = other
                    old.layout_all()
            elif old is not None:
                old.hide()
                old.screen = None
            target.group = group
            group.screen = target
            group.layout_all()
        self._current_screen = target.index
        if focus:
            self.focus_group(group)
        self.update_status()

    def move_window_to_group(self, win: Window, name: str, switch_group: bool = False) -> None:
        target = self.groups_map.get(name)
        src = win.group
        if target is None or src is None or target is src:
            return
        floating = win in src.floating
        src.remove(win)
        target.add(win, floating=floating)
        if target.screen is None:
            self.hide_window(win, self._home_screen(target))
        if switch_group:
            self.show_group(target, focus=False)
            self.focus_window(win)
        else:
            self.focus_group(src)
        self.relayout()
        self.update_status()

    def toggle_floating(self, win: Window) -> None:
        group = win.group
        if group is None:
            return
        make_floating = win not in group.floating
        group.set_floating(win, make_floating)
        if make_floating and group.screen is not None:
            self.place_window(win, group.screen.rect.centered(0.6, 0.7))
            win.ax.raise_()
        group.layout_all()

    def toggle_fullscreen(self, win: Window) -> None:
        group = win.group
        if group is None:
            return
        if group.fullscreen is win:
            group.fullscreen = None
            if win in group.floating and win.pre_fullscreen_rect is not None:
                self.place_window(win, win.pre_fullscreen_rect)
        else:
            win.pre_fullscreen_rect = win.ax.frame()
            group.fullscreen = win
        group.layout_all()

    # ======================================================================
    # status bar
    # ======================================================================

    def status_text(self) -> str:
        parts = []
        for s in self.screens:
            items = []
            for g in self.groups:
                if g.screen is s:
                    focused = s.index == self._current_screen
                    items.append(f"[{g.label}]" if focused else f"({g.label})")
                elif g.screen is None and g.windows and self._home_screen(g) is s:
                    items.append(g.label)
            parts.append(" ".join(items))
        layout = self.current_screen.group.layout.name if self.current_screen.group else ""
        return "  │  ".join(parts) + f"   {layout}"

    def update_status(self) -> None:
        if self._status is not None and self.screens:
            self._status.set_text(self.status_text())
