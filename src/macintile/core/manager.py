"""The window manager.

Joins the native layer (apps, windows, input, menu bar) to the core (groups,
layouts, screens) and runs commands.

The qtile-like methods at the top are what `lazy` commands and user
functions in the config call.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from collections.abc import Callable
from typing import Any

from macintile import confreader, geometry, paths, permission, popup
from macintile.bar.layout import bar_geometry, reserve
from macintile.bar.manager import BarManager
from macintile.confreader import Config, ConfigError
from macintile.core import state
from macintile.geometry import Rect, hide_position
from macintile.group import Group
from macintile.layout import Layout
from macintile.native import (
    ax,
    desktop,
    displays,
    menubaritem,
    popuppanel,
    runloop,
    settings,
    skylight,
    wallpaper,
)
from macintile.native import image as native_image
from macintile.native import popup as native_popup
from macintile.native.apps import AppTracker
from macintile.native.border import Border
from macintile.native.events import observe_screens
from macintile.native.input import HotkeyTap, mouse_down, user_switched_focus
from macintile.native.notify import notify
from macintile.native.statusbar import StatusBar
from macintile.options import check_number
from macintile.popupstyle import DrawnStyle, PopupStyle
from macintile.popupstyle.base import MARGIN, Spot, check_at
from macintile.rules import Kind, classify, wants_center
from macintile.screen import Screen, affine_screen, assign_groups
from macintile.status import format_status, screen_status
from macintile.widget.base import Widget
from macintile.window import Window

log = logging.getLogger(__name__)

FOCUS_DELAY = 0.02  # coalesce bursts of focus notifications
REFOCUS_AFTER_CLOSE = 1.0  # seconds; see _follow_into_hidden_group
DESKTOP_CLICK_HOLDS = 1.0  # seconds; see _on_click
CLICK_SYNC = 0.1  # seconds after a click on a window to read the focus
STICKY_CLICK_SLACK = 0.05  # seconds: a click this close to it took focus
FLOAT_SIZE = (0.6, 0.7)  # of the screen, for windows made floating
PLACE_AGAIN = 0.2  # s before a window that came out short is placed again
PLACE_TRIES = 2  # how many times
MOVE_SETTLE = 0.3  # s without moves (and mouse up) before a drag counts
BORDER_RADIUS = 10  # a border's corners when macOS won't say the window's


class WindowManager:
    """The window manager: groups, screens, windows, and the commands keys run.

    `lazy.<command>()` in a config runs the method of that name here;
    `lazy.window`, `lazy.group`, `lazy.layout` and `lazy.screen` reach the
    objects it selects (see `select`).
    """

    def __init__(self, config: Config) -> None:
        self.config = config
        self.keymap = confreader.build_keymap(config.keys)
        self.groups = [
            Group(self, spec, config.layouts) for spec in config.groups
        ]
        self.groups_map = {g.name: g for g in self.groups}
        self.screens: list[Screen] = []
        self.windows: dict[Any, Window] = {}
        self._focused: Window | None = None
        self._border: Border | None = None
        self._border_scheduled = False
        self.apps = AppTracker(
            classify=lambda w: classify(w, self.config.float_rules),
            on_windows=self._on_windows,
            on_focus=self._schedule_focus_sync,
            on_close=self._on_close,
            on_moved=self._on_moved,
        )
        self._pressed: Any = None  # the key whose commands run now
        self._current_screen = 0
        # Screen focused while it shows an empty group (see focus_group).
        self._sticky_screen: int | None = None
        self._sticky_since = 0.0  # when it was set
        self._last_close = 0.0
        self._focus_scheduled = False
        self._last_move = 0.0
        self._user_moved = False  # a window was dragged (mouse held)
        self._desktop_click: tuple[float, int] | None = None  # (when, screen)
        self._move_check_scheduled = False
        self._started = False  # start() ran: the menu bar item may exist
        # groups from the macintile before this one, by window
        self._saved: dict[str, state.Saved] = {}
        # by screen index: the group a display that went away was showing,
        # to show again when it comes back (the lid opened, plugged in)
        self._gone: dict[int, str] = {}
        self._stopped = False
        self._hotkeys: HotkeyTap | None = None
        self._status: StatusBar | None = None
        self._screen_observer: Any = None
        self._bars = BarManager(self)
        # while a click in a bar runs: where the clicked widget is, and
        # the widget (its popup style; a second click on it closes its
        # popup)
        self.click_anchor: Rect | None = None
        self.click_widget: Widget | None = None
        self.click_owner: object = None  # the clicked widget, or (it, piece)
        # the menu bar was set to hide when the bars were placed
        self.menu_bar_hidden = False

    # ======================================================================
    # qtile-like API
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
    def current_layout(self) -> Layout:
        return self.current_group.layout

    @property
    def focused(self) -> Window | None:
        return self._focused

    @focused.setter
    def focused(self, win: Window | None) -> None:
        if win is not self._focused:
            self._focused = win
            self._schedule_border()

    @property
    def current_window(self) -> Window | None:
        w = self.focused
        if (
            w is not None
            and w.group is not None
            and w.group.screen is not None
        ):
            return w
        return None

    def select(self, sel: str, key: Any) -> Any:
        """Resolve a `lazy` selector (`lazy.group["2"]` etc.)."""
        if sel == "layout":
            group = self.current_group
            return group.layout if key is None else group.layouts[key]
        if sel == "window":
            return self.current_window
        if sel == "group":
            return (
                self.current_group
                if key is None
                else self.groups_map.get(str(key))
            )
        if sel == "screen":
            if key is None:
                return self.current_screen
            return self.screens[key] if 0 <= key < len(self.screens) else None
        return None

    def spawn(self, cmd: str | list[str]) -> None:
        """Run a command, detached: `lazy.spawn("open -a Safari")`.

        Args:
            cmd: A shell command line, or a list of arguments (no shell).
        """
        subprocess.Popen(
            cmd,
            shell=isinstance(cmd, str),
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def function(
        self, fn: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> Any:
        """Call `fn` with the window manager: `lazy.function(fn, *args)`.

        Args:
            fn: Called as `fn(wm, *args, **kwargs)`.
            *args: Passed on to `fn`.
            **kwargs: Passed on to `fn`.

        Returns:
            What `fn` returns.
        """
        return fn(self, *args, **kwargs)

    def open_menu_bar_item(self, app: str, item: str | None = None) -> None:
        """Open the menu of an app's item in the macOS menu bar.

        From a click in the bar it opens under the clicked widget, else where
        the app puts it.

        Args:
            app: Its name, executable name or bundle id.
            item: Which of its items, by identifier, e.g.
                `"com.apple.menuextra.wifi"` of `"com.apple.controlcenter"`.
                None: its first.
        """
        found = menubaritem.find(app, item)
        if found is None:
            log.info(
                "open_menu_bar_item: no menu bar item %r of %r", item, app
            )
            return
        self._open_menu_at_click(found)

    def show_popup(
        self,
        entries: popup.Entries,
        style: PopupStyle | None = None,
        at: str | tuple[float, float] | None = None,
        margin: float = MARGIN,
    ) -> None:
        """Show a widget's own menu (`macintile.popup`).

        It opens under the clicked widget while a click in the bar runs, else
        at the pointer. Its lazy commands run on this window manager. The key
        that opened it closes it when pressed again.

        Args:
            entries: Its lines, or a function returning them (called now).
            style: How it looks. None: the standard macOS menu.
            at: Where it opens, on the current display: "center"; a corner,
                "top_left", "top_right", "bot_left" or "bot_right"; or its
                top-left as `(x, y)`, points from the display's. Moved to fit
                if it would run off the display. None: under the clicked
                widget, or at the pointer.
            margin: Points between it and the edges, in a corner. Only for the
                corners: "center" and `(x, y)` ignore it.
        """
        spot = None
        if at is not None:
            try:
                check_number("show_popup", "margin", margin)
                screen = self.current_screen
                frame = screen.frame
                clear = popuppanel.screen_at(*frame.center)
                spot = Spot(check_at(at), frame, screen.rect, margin, clear)
            except ValueError as e:
                log.error("%s", e)
        lines = popup.bind(popup.contents(popup.given(entries, self)), self)
        owner = self.click_owner
        if owner is None:
            owner = self._pressed
        if isinstance(style, DrawnStyle):
            native_popup.close()
            popuppanel.show(style, lines, self.click_anchor, owner, spot)
        else:
            popuppanel.close()
            native_popup.show(lines, self.click_anchor, spot, owner)

    def open_settings(self, page: str = "") -> None:
        """Open System Settings at `page`.

        "wifi", "bluetooth", "sound", "displays", "focus", "battery",
        "control_center"; "" the app.
        """
        settings.open_page(page)

    def toggle_menu_bar(self) -> None:
        """Hide the bars to reach the system menu bar, or show them again.

        With the menu bar set to hide, the pointer at the top brings it down
        where the bars were. Windows stay where they are.
        """
        self._bars.toggle()

    def open_apple_menu(self) -> None:
        """Open the Apple menu (About This Mac, System Settings, Sleep, ...).

        From a click in the bar it opens under the clicked widget, else at the
        top left of the display whose menu bar is active.
        """
        item = menubaritem.apple_menu()
        if item is None:
            log.info("open_apple_menu: no app in front to open it from")
            return
        self._open_menu_at_click(item)

    def open_app_menu(self, pid: int, index: int, title: str) -> None:
        """Open a menu of an app's menu bar, as an `AppMenu` title does.

        Under the clicked title, else where macOS puts it.

        Args:
            pid: The app.
            index: The menu's index in its menu bar.
            title: The menu's title.
        """
        item = menubaritem.menu_bar_item(pid, index, title)
        if item is None:
            log.info("open_app_menu: %r has no menu %r", pid, title)
            return
        self._open_menu_at_click(item)

    def _open_menu_at_click(self, item: Any) -> None:
        """Open a menu bar item's menu.

        Under the clicked widget while a click in the bar runs, else where
        macOS puts it. A standard menu clicked from a widget with a drawn popup
        style is shown in that style (picking an item presses it in the app's
        menu).
        """
        anchor, clicked = self.click_anchor, self.click_widget
        style = clicked.popup if clicked is not None else None
        if anchor is not None and isinstance(style, DrawnStyle):
            entries = menubaritem.read_menu(item)
            if entries:
                popuppanel.show(
                    style,
                    menubaritem.popup_entries(entries),
                    anchor,
                    self.click_owner,
                )
                return
        screen = (
            self._screen_at(*anchor.center) if anchor is not None else None
        )
        frame = screen.frame if screen is not None else None
        menubaritem.open_menu(item, anchor, frame)

    def next_layout(self) -> None:
        """Switch the current group to its next layout."""
        self.current_group.next_layout()

    def prev_layout(self) -> None:
        """Switch the current group to its previous layout."""
        self.current_group.prev_layout()

    def focus_screen(self, index: int) -> None:
        """Focus screen `index` and its group's window.

        Args:
            index: The screen: 0 is the main display, then left to right.
                Out of range does nothing.
        """
        if 0 <= index < len(self.screens):
            self._current_screen = index
            group = self.screens[index].group
            if group is not None:
                self.focus_group(group)
            self.update_status()

    def next_screen(self) -> None:
        """Focus the next screen, wrapping around."""
        self.focus_screen((self._current_screen + 1) % len(self.screens))

    def prev_screen(self) -> None:
        """Focus the previous screen, wrapping around."""
        self.focus_screen((self._current_screen - 1) % len(self.screens))

    def reload_config(self) -> None:
        """Re-read the config and apply all of it, like qtile.

        Keys, float rules, groups and layouts. A broken config keeps the old
        one, and a notification says what is wrong.
        """
        loaded = self._load_config("Config not reloaded")
        if loaded is None:
            return
        new, groups = loaded
        self.config = new
        native_image.clear()  # pictures changed on disk: read again
        self.keymap = confreader.build_keymap(new.keys)
        if self._hotkeys is not None:
            self._hotkeys.keymap = self.keymap
        if self._started:
            self._sync_status_bar()
            self._update_screen_geometry()  # the bars may have changed
            self._bars.sync()
            self._set_wallpapers()
        self.replace_groups(groups)
        try:
            self.sync_focus(follow=False)
        except Exception:
            log.exception("focus sync failed")
        log.info(
            "reloaded the config: %d keys, %d groups, layouts %s",
            len(new.keys),
            len(groups),
            ", ".join(layout.name for layout in new.layouts),
        )

    def _load_config(self, failed: str) -> tuple[Config, list[Group]] | None:
        """The config read again, and its groups.

        Args:
            failed: The title of the notification if it is broken.

        Returns:
            None if it is broken: logged, and shown in a notification.
        """
        try:
            new = confreader.load(self.config.path)
            return new, [Group(self, spec, new.layouts) for spec in new.groups]
        except (ConfigError, ValueError) as e:
            log.error("%s: %s", failed, e)
            notify(failed, str(e))
        except Exception as e:  # a mistake validate() doesn't know
            log.exception("%s", failed)
            notify(failed, repr(e))
        return None

    def replace_groups(self, groups: list[Group]) -> None:
        """Swap in new groups (from a reloaded config).

        Screens keep showing the group of the same name; windows stay in the
        group of the same name, tiled, floating or fullscreen as they were;
        windows whose group is gone join the group shown on their screen.
        """
        by_name = {g.name: g for g in groups}
        old = self.groups
        # where each old group's windows are (or belong), before the swap
        where = {g: g.screen or self.home_screen(g) for g in old}
        previous = [
            by_name.get(s.group.name) if s.group is not None else None
            for s in self.screens
        ]
        self.groups, self.groups_map = groups, by_name
        assign_groups(self.screens, groups, previous)
        for g in old:
            target = by_name.get(g.name) or where[g].group or groups[0]
            for win in g.windows:
                target.add(win, floating=win in g.floating)
            for win in g.focus_history:
                target.focus(win)
            if g.fullscreen is not None and target.fullscreen is None:
                target.fullscreen = g.fullscreen
        for g in groups:
            if g.screen is None:
                for win in g.windows:
                    self.hide_window(win, self.home_screen(g))
        self._sticky_screen = None
        self.relayout()
        self.update_status()

    def restart(self) -> None:
        """Restart macintile in place, picking up its code and config afresh.

        It restores the windows, then execs the same command again. Same
        process, so the service's launcher (and its Accessibility permission)
        stays, and launchd doesn't hold the restart back.

        Like qtile, not with a broken config, which the new macintile
        would fail to start with: this one keeps running, and a
        notification says what is wrong.
        """
        if self._load_config("Not restarted: broken config") is None:
            return
        log.info("restarting")
        env = {**permission.restart_env(), **self._shown().env()}
        self.stop()
        sys.stdout.flush()
        sys.stderr.flush()
        try:
            os.execve(
                sys.executable,
                [sys.executable, *sys.orig_argv[1:]],
                env,
            )
        except OSError:
            # stopped already: exit, for launchd to start a new one
            log.exception("could not restart")
            logging.shutdown()
            os._exit(1)

    def shutdown(self) -> None:
        """Quit macintile; hidden windows come back on screen."""
        log.info("shutting down")
        self.stop()
        runloop.quit()

    def retile(self) -> None:
        """Look for windows afresh, and lay every shown group out again."""
        self.apps.rescan()
        self.relayout()
        self.update_status()

    def cycle_group(self, screen: Screen, step: int) -> None:
        """Show the next/previous group that belongs on `screen`."""
        candidates = [g for g in self.groups if self.home_screen(g) is screen]
        if screen.group not in candidates or len(candidates) < 2:
            return
        idx = candidates.index(screen.group)
        self.show_group(candidates[(idx + step) % len(candidates)], screen)

    # ======================================================================
    # lifecycle
    # ======================================================================

    def run(self) -> None:
        """Start, then run until macintile quits."""
        runloop.init(on_quit=self.stop)
        self.start()
        runloop.run()

    def start(self) -> None:
        """Take over: screens and bars, then the open windows, laid out.

        Raises:
            RuntimeError: The keyboard event tap could not be made (no
                Accessibility or Input Monitoring permission).
        """
        self._setup_screens()
        shown = state.take_shown()
        if shown is not None:
            self._show_again(shown)
        self._bars.sync()
        self._set_wallpapers()
        self._started = True
        self._saved = state.load(paths.saved_groups_file())
        self._sync_status_bar()
        self._border = Border()
        self._screen_observer = observe_screens(self._on_screens_changed)
        self.apps.start()
        self.relayout()
        if shown is not None:
            self._focus_again(shown)
        else:
            self.sync_focus(follow=False)
        self._hotkeys = HotkeyTap(self.keymap, self.run_key, self._on_click)
        if not self._hotkeys.start():
            raise RuntimeError("could not create the keyboard event tap")
        self.update_status()
        log.info(
            "macintile running: %d screen(s), %d window(s)",
            len(self.screens),
            len(self.windows),
        )

    def _shown(self) -> state.Shown:
        """What is shown and focused, for a restart to bring back."""
        focused = self.focused
        return state.Shown(
            [s.group.name if s.group else None for s in self.screens],
            self._current_screen,
            state.key_of(focused.ax.key) if focused is not None else None,
        )

    def _show_again(self, shown: state.Shown) -> None:
        """After a restart, show the groups that were shown.

        Those still in the config, unless the number of displays changed.
        """
        if len(shown.groups) != len(self.screens):
            return
        previous = [
            self.groups_map.get(name) if name is not None else None
            for name in shown.groups
        ]
        assign_groups(self.screens, self.groups, previous)
        if 0 <= shown.current < len(self.screens):
            self._current_screen = shown.current

    def _focus_again(self, shown: state.Shown) -> None:
        """After a restart, focus the window that had focus.

        If it is in the group shown again; else that group's.
        """
        group = self.current_screen.group
        if group is None:
            self.sync_focus(follow=False)
            return
        for win in group.windows:
            if shown.focused and state.key_of(win.ax.key) == shown.focused:
                self.focus_window(win)
                return
        self.focus_group(group)

    def stop(self) -> None:
        """Stop reacting and bring every parked window back on screen."""
        if self._stopped:
            return
        self._stopped = True
        self.apps.stop()
        if self._hotkeys is not None:
            self._hotkeys.stop()
        if self._border is not None:
            self._border.hide()
        self._bars.stop()
        try:
            self.save_groups()
        except Exception:
            log.exception("could not save the groups")
        for win in list(self.windows.values()):
            if win.hidden and win.group is not None:
                # back where it was, if that display is still there
                r = win.saved_rect
                was_on = self._screen_at(*r.center) if r else None
                try:
                    self.restore_window(
                        win, was_on or self.home_screen(win.group)
                    )
                except Exception:
                    log.exception("could not restore %r", win)
        log.info("restored windows; bye")

    # ======================================================================
    # screens
    # ======================================================================

    def _setup_screens(self) -> bool:
        """Set up a screen per display, each showing its group.

        The group it showed, or that it showed before it went away. False if
        macOS reports no display (all asleep, the lid closing): the screens are
        kept, for the displays to come back to.
        """
        geometry = self._screen_geometry()
        if not geometry and self.screens:
            log.info("no displays; keeping the screens until they are back")
            return False
        previous = [s.group for s in self.screens]
        for s in self.screens[len(geometry) :]:
            if s.group is not None:
                self._gone[s.index] = s.group.name
        for i in range(len(previous), len(geometry)):
            g = self.groups_map.get(self._gone.pop(i, ""))
            if g in previous:  # shown on a display that stayed meanwhile
                previous[previous.index(g)] = None
            previous.append(g)
        self.screens = [
            Screen(self, i, rect, frame, bars)
            for i, (rect, frame, bars) in enumerate(geometry)
        ]
        assign_groups(self.screens, self.groups, previous)
        self._current_screen = min(self._current_screen, len(self.screens) - 1)
        # screen indexes held from before: the displays changed under them
        self._sticky_screen = None
        self._desktop_click = None
        return True

    def _screen_geometry(self) -> list[tuple[Rect, Rect, dict[str, Any]]]:
        """(usable rect, frame, bar geometries by position) per display.

        A display's bars take their room from the rect its windows get.
        """
        configured = [s.bars for s in self.config.screens]
        self.menu_bar_hidden = any(configured) and displays.menu_bar_hidden()
        menu_bar = displays.menu_bar_height() if self.menu_bar_hidden else 0
        out: list[tuple[Rect, Rect, dict[str, Any]]] = []
        for i, d in enumerate(displays.screen_rects()):
            bars = configured[i] if i < len(configured) else {}
            rect, geos = d.rect, {}
            for position, bar in bars.items():
                geo = bar_geometry(
                    d.frame,
                    d.rect,
                    bar.size,
                    self.menu_bar_hidden,
                    d.notch,
                    menu_bar,
                    bar.margin,
                    position,
                )
                rect = reserve(rect, geo.rect, position)
                geos[position] = geo
            out.append((rect, d.frame, geos))
        return out

    def _set_wallpapers(self) -> None:
        """Each display's `Screen(wallpaper=...)`, if it has one."""
        specs = self.config.screens  # a display without one: none
        ns_screens = displays.ordered_screens()
        for spec, ns_screen in zip(specs, ns_screens, strict=False):
            if spec.wallpaper is None:
                continue
            try:
                wallpaper.set_wallpaper(
                    ns_screen, spec.wallpaper, spec.wallpaper_mode
                )
            except Exception:
                log.exception("could not set the wallpaper %s", spec.wallpaper)

    def _update_screen_geometry(self) -> None:
        """Re-measure the screens in place (a reloaded config's bars).

        If the displays themselves changed, set them up afresh.
        """
        dims = self._screen_geometry()
        if len(dims) != len(self.screens):
            if self._setup_screens():
                self._park_hidden()
            return
        for screen, (rect, frame, bars) in zip(
            self.screens, dims, strict=True
        ):
            screen.rect, screen.frame, screen.bars = rect, frame, bars

    def screens_changed(self) -> None:
        """The displays, or the room on them, changed."""
        self._on_screens_changed()

    def home_screen(self, group: Group) -> Screen:
        """Where a group belongs: its affine screen, else the primary one."""
        return affine_screen(group, self.screens) or self.screens[0]

    def _target_screen(self, group: Group) -> Screen:
        """Where to show a group: its affine screen, else the current one."""
        return affine_screen(group, self.screens) or self.current_screen

    def _on_screens_changed(self) -> None:
        log.info("display configuration changed")
        if not self._setup_screens():
            return
        self._bars.sync()
        self._set_wallpapers()
        self._park_hidden()
        self.relayout()
        self.update_status()

    def _park_hidden(self) -> None:
        """Park hidden windows again after the displays changed.

        The windows of hidden groups, and the hidden windows of shown ones
        (stacked in a column, say): where they were parked may be on screen
        now.
        """
        for g in self.groups:
            for win in g.windows:
                if g.screen is None:
                    self.hide_window(win, self.home_screen(g), force=True)
                elif win.hidden and win is not g.fullscreen:
                    self.hide_window(win, g.screen, force=True)

    # ======================================================================
    # windows coming and going (from AppTracker)
    # ======================================================================

    def _on_windows(
        self,
        added: list[tuple[ax.AXWindow, Kind]],
        removed: list[Any],
        initial: bool,
    ) -> None:
        touched: set[Group] = set()
        lost_focus = False
        for key in removed:
            win = self.windows.pop(key, None)
            if win is not None:
                lost_focus |= win is self.focused
                if win.group is not None:
                    touched.add(win.group)
                self._forget(win)
        for axw, kind in added:
            touched.add(self._manage(axw, kind, initial))
        for g in touched:
            if g.screen is not None:
                g.layout_all()
        self.update_status()
        if lost_focus:  # like qtile: focus the next window in the group
            self.focus_group(self.current_group)
        else:
            self._schedule_focus_sync()

    def save_groups(self) -> None:
        """Write down each window's group, for the next macintile."""
        windows = {}
        for key, win in self.windows.items():
            k = state.key_of(key)
            if k is not None and win.group is not None:
                windows[k] = state.Saved(win.group.name, win.floating)
        state.save(paths.saved_groups_file(), windows)
        log.info("saved the groups of %d window(s)", len(windows))

    def _manage(self, axw: ax.AXWindow, kind: Kind, initial: bool) -> Group:
        win = Window(axw, self)
        self.windows[axw.key] = win
        k = state.key_of(axw.key)
        saved = self._saved.pop(k, None) if k is not None else None
        if saved is not None and saved.group in self.groups_map:
            # the group the macintile before this one had it in
            group = self.groups_map[saved.group]
            kind = "float" if saved.floating else "tile"
            log.debug("%r: back in group %s", win, group.name)
        else:
            group = self._group_for_new_window(win, initial)
        group.add(win, floating=kind == "float")
        log.debug("managing %r in group %s (%s)", win, group.name, kind)
        if initial and kind == "float":
            # before any parking: a parked window is off every screen too
            self._rescue(win, group)
        if group.screen is None:  # matched to a group not shown
            self.hide_window(win, self.home_screen(group))
        elif (
            not initial
            and kind == "float"
            and saved is None
            and group.screen is not None
            and wants_center(axw, self.config.float_rules)
        ):
            frame = win.ax.frame()
            if frame is not None:
                r = group.screen.rect.centered_size(frame.w, frame.h)
                win.ax.move(r.x, r.y)
        elif group.unplaced(win):
            self._onto_its_screen(win, group.screen)
        return group

    def _onto_its_screen(self, win: Window, screen: Screen) -> None:
        """Bring a new window no layout places to its group's screen.

        If it opened on another: macOS opens windows on the display that last
        had a focused one, not on an empty group's, nor on that of the group
        whose `matches` it matches. Left there, the next move check would put
        it in the group shown there.
        """
        frame = win.ax.frame()
        if frame is not None and self._screen_at(*frame.center) is not screen:
            self._float_onto(win, screen)

    def _rescue(self, win: Window, group: Group) -> None:
        """At startup, bring back a floating window that is off every screen.

        One a crashed macintile left parked. Tiled ones come back when their
        group is laid out.
        """
        frame = win.ax.frame()
        screens = [s.frame for s in self.screens]
        if frame is None or not geometry.stranded(frame, screens):
            return
        log.info("bringing back %r, left off-screen", win)
        self.restore_window(win, group.screen or self.home_screen(group))

    def _forget(self, win: Window) -> None:
        log.debug("forgetting %r", win)
        if win.group is not None:
            win.group.remove(win)
        if self.focused is win:
            self.focused = None

    def _group_for_new_window(self, win: Window, initial: bool) -> Group:
        """New windows join the first group whose `matches` they match.

        Else the current group, or at startup the group of the screen they are
        on.
        """
        for group in self.groups:
            if any(m.compare(win.ax) for m in group.matches):
                return group
        if initial and len(self.screens) > 1:
            frame = win.ax.frame()
            if frame is not None:
                for s in self.screens:
                    if (
                        s.frame.contains_point(*frame.center)
                        and s.group is not None
                    ):
                        return s.group
        return self.current_group

    def _on_close(self) -> None:
        self._last_close = time.monotonic()

    # ======================================================================
    # windows dragged to another screen
    # ======================================================================

    def _on_moved(self) -> None:
        self._schedule_border()  # the focused window may be the one moving
        self._last_move = time.monotonic()
        if mouse_down():  # the user drags; our own moves come mouse up
            self._user_moved = True
        if not self._move_check_scheduled:
            self._move_check_scheduled = True
            runloop.call_later(MOVE_SETTLE, self._run_move_check)

    def _run_move_check(self) -> None:
        """Settle the moves once the drag is over.

        Mouse up, and nothing moved for a moment.
        """
        settling = time.monotonic() - self._last_move < MOVE_SETTLE
        if settling or mouse_down():
            runloop.call_later(MOVE_SETTLE, self._run_move_check)
            return
        self._move_check_scheduled = False
        try:
            self.settle_moves()
        except Exception:
            log.exception("checking moved windows failed")

    def settle_moves(self) -> None:
        """After windows moved.

        Those now on another screen change groups; and if the user dragged or
        resized one, tiled windows go back to their tiles (floating ones stay
        where they were put).
        """
        self.adopt_moved_windows()
        if not self._user_moved:
            return
        self._user_moved = False
        for screen in self.screens:
            if screen.group is not None:
                screen.group.layout_all()

    def adopt_moved_windows(self) -> None:
        """Move windows dragged onto another screen to the group shown there.

        Floating or tiled as they were; both groups are laid out again.
        """
        touched: set[Group] = set()
        moved: Window | None = None
        for win in list(self.windows.values()):
            src = win.group
            if win.hidden or src is None or src.screen is None:
                continue
            frame = win.ax.frame()
            if frame is None:
                continue
            dest = self._screen_at(*frame.center)
            if dest is None or dest is src.screen or dest.group is None:
                continue
            log.info(
                "%r dragged to screen %d: joins group %s",
                win,
                dest.index,
                dest.group.name,
            )
            floating = win in src.floating
            src.remove(win)
            dest.group.add(win, floating=floating)
            touched |= {src, dest.group}
            moved = win
        for group in touched:
            group.layout_all()
        if moved is not None and moved.group is not None:
            self.focused = moved
            if moved.group.screen is not None:
                self._current_screen = moved.group.screen.index
            moved.group.focus(moved)
        if touched or moved is not None:
            self.update_status()

    def _screen_at(self, x: float, y: float) -> Screen | None:
        for screen in self.screens:
            if screen.frame.contains_point(x, y):
                return screen
        return None

    # ======================================================================
    # focus from the OS
    # ======================================================================

    def _schedule_focus_sync(self) -> None:
        if not self._focus_scheduled:
            self._focus_scheduled = True
            runloop.call_later(FOCUS_DELAY, self._run_focus_sync)

    def _run_focus_sync(self) -> None:
        self._focus_scheduled = False
        try:
            self.sync_focus(follow=True)
        except Exception:
            log.exception("focus sync failed")

    def sync_focus(self, follow: bool) -> None:
        """Update our idea of focus from the OS.

        Args:
            follow: The OS moved focus (an event), so we may switch groups to
                go along with it.
        """
        key = self.apps.focused_window_key()
        win = self.windows.get(key) if key is not None else None
        if self._held_by_desktop_click(win):
            return
        sticky = self._sticky_screen
        if sticky is not None and self._keep_sticky(win, follow, sticky):
            return
        if win is None or win.group is None:
            self.focused = None
            return
        if win.group.screen is None and not self._follow_into_hidden_group(
            win, follow
        ):
            return
        self.focused = win
        if win.group.screen is not None:
            self._current_screen = win.group.screen.index
        win.group.focus(win)
        self.update_status()

    def _on_click(self, x: float, y: float) -> None:
        """Make a screen current when its desktop is clicked.

        A click with no window under it, as qtile's click-to-focus does, so the
        next window opens there. No window gets focus, so this is the only sign
        of it.
        """
        if self._bars.contains(x, y):
            return  # the bar's own click handles it
        self._desktop_click = None  # a click on a window: focus follows it
        screen = self._screen_at(x, y)
        if screen is None:
            return
        if desktop.window_at(x, y):
            # macOS says nothing when the window had focus already (a
            # desktop click on another screen took only ours): look
            runloop.call_later(CLICK_SYNC, self._sync_after_click)
            return
        self._desktop_click = (time.monotonic(), screen.index)
        empty = screen.group is None or not screen.group.windows
        self._sticky_screen = screen.index if empty else None
        self._sticky_since = time.monotonic()
        if screen.index != self._current_screen or self.focused is not None:
            log.debug("focus: desktop click on screen %d", screen.index)
            self._current_screen = screen.index
            self.focused = None
            self.update_status()

    def _sync_after_click(self) -> None:
        try:
            self.sync_focus(follow=True)
        except Exception:
            log.exception("focus after a click failed")

    def _held_by_desktop_click(self, win: Window | None) -> bool:
        """Keep the clicked screen just after a desktop click.

        macOS activates Finder, which may report a window on another screen.
        True if the focus change is ignored.
        """
        click = self._desktop_click
        if click is None or time.monotonic() - click[0] > DESKTOP_CLICK_HOLDS:
            return False
        screen = win.group.screen if win and win.group else None
        if screen is not None and screen.index == click[1]:
            return False
        self.focused = None
        self._current_screen = click[1]
        self.update_status()
        return True

    def _keep_sticky(
        self, win: Window | None, follow: bool, sticky: int
    ) -> bool:
        """Ignore focus changes macOS makes while an empty group holds focus.

        Such as an app quitting and the last used one coming back; a click,
        cmd-tab or a window on that screen ends it. True if ignored.
        """
        on_sticky = (
            win is not None
            and win.group is not None
            and win.group.screen is not None
            and win.group.screen.index == sticky
        )
        # a click since the empty screen took focus (not the very click
        # that gave it focus, on its desktop)
        since = time.monotonic() - self._sticky_since - STICKY_CLICK_SLACK
        clicked = user_switched_focus(max(0.0, min(1.0, since)))
        if on_sticky or clicked:
            self._sticky_screen = None
            return False
        self.focused = None
        if win is not None and follow:
            log.debug(
                "focus: ignoring OS focus on %r; empty screen keeps it", win
            )
            self._focus_desktop(self.screens[sticky])
        return True

    def _follow_into_hidden_group(self, win: Window, follow: bool) -> bool:
        """The OS focused a window in a hidden group.

        Show its group (cmd-tab, a dock click) unless a window just closed:
        then the OS picked some other window of the app, so refocus the current
        group.

        Args:
            win: The window.
            follow: Whether the OS moved focus itself (an event).

        Returns:
            True if focus goes to `win`.
        """
        if not follow:
            self.focused = None
            return False
        if time.monotonic() - self._last_close < REFOCUS_AFTER_CLOSE:
            self.focused = None
            self.focus_group(self.current_group)
            return False
        assert win.group is not None
        self.show_group(win.group, focus=False)
        return True

    # ======================================================================
    # keys
    # ======================================================================

    def run_key(self, key: Any) -> None:
        """Run a `Key`'s commands, as pressing it does."""
        log.debug("key %r", key)
        self._desktop_click = None  # keys say where focus goes now
        before_key, self._pressed = self._pressed, key
        try:
            self.sync_focus(follow=False)
            group = self.current_group
            before = group.layout.current_window
            for cmd in key.commands:
                cmd(self)
            # a layout command (left, down, ...) moved the layout's focus
            after = group.layout.current_window
            if (
                self.current_group is group
                and isinstance(after, Window)
                and after is not before
            ):
                self.focus_window(after)
            self.after_command()
        except Exception:
            log.exception("error running %r", key)
        finally:
            self._pressed = before_key

    def after_command(self) -> None:
        """After a command ran (a key, a click in the bar).

        Lay out and show the new state.
        """
        self.relayout()
        self.update_status()

    # ======================================================================
    # geometry primitives (used by Group)
    # ======================================================================

    def place_window(self, win: Window, rect: Rect) -> bool:
        """Put `win` at `rect`.

        True if it came out larger than asked (the app has a minimum size):
        `win.min_size` has grown, and a layout should be arranged again.
        """
        win.ax.set_frame(rect)
        win.hidden = False
        got = win.ax.frame()
        if got is None:
            return False
        r = rect.rounded()
        win.placed = r
        if _short_of(got, r):
            # moved onto another display, an app may size it for the one
            # it was on (a new window, say): once it knows, again
            runloop.call_later(PLACE_AGAIN, self._place_again, win, r, 1)
        mw, mh = win.min_size
        if got.w > r.w + 1 and got.w > mw:
            mw = got.w
        if got.h > r.h + 1 and got.h > mh:
            mh = got.h
        if (mw, mh) == win.min_size:
            return False
        log.debug("%r: minimum size %gx%g", win, mw, mh)
        win.min_size = (mw, mh)
        return True

    def _place_again(self, win: Window, r: Rect, tries: int) -> None:
        """Set a window's frame again if it came out wrong.

        Smaller than its place, or elsewhere: a few times, while it is still
        meant there.
        """
        if win.group is None or win.hidden or win.placed != r:
            return  # closed, parked or placed anew since
        got = win.ax.frame()
        if got is None or not _short_of(got, r):
            return
        log.debug("%r came out at %s, not %s: placing it again", win, got, r)
        win.ax.set_frame(r)
        if tries < PLACE_TRIES:
            runloop.call_later(
                PLACE_AGAIN, self._place_again, win, r, tries + 1
            )

    def hide_window(
        self, win: Window, screen: Screen, force: bool = False
    ) -> None:
        """Park a window off `screen`; remember where it was."""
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
        """Bring a parked window back onto `screen`.

        Where it was; else, if it was on another screen, to the same spot on
        this one; else centred. Its size is kept (cut to fit).
        """
        r = win.saved_rect
        if r is None:
            r = screen.rect.centered(*FLOAT_SIZE)
        elif not screen.rect.contains_point(*r.center):
            was_on = self._screen_at(*r.center)
            if was_on is not None:
                r = r.moved_between(was_on.rect, screen.rect)
            else:  # that display is gone
                r = screen.rect.centered_size(
                    min(r.w, screen.rect.w), min(r.h, screen.rect.h)
                )
        win.ax.set_frame(r)
        win.hidden = False

    def carry_window(self, win: Window, src: Screen, dest: Screen) -> None:
        """Take a floating window from `src` to the same spot on `dest`.

        As its group moves there.
        """
        frame = win.ax.frame()
        if frame is not None:
            win.ax.set_frame(frame.moved_between(src.rect, dest.rect))

    def raise_window(self, win: Window) -> None:
        win.ax.raise_()

    def relayout(self) -> None:
        """Lay out the group shown on each screen."""
        for s in self.screens:
            if s.group is not None:
                s.group.layout_all()

    # ======================================================================
    # focus and group commands
    # ======================================================================

    def focus_window(self, win: Window | None) -> None:
        """Focus `win`, and make its screen the current one.

        Args:
            win: The window. None, or one not in a group, does nothing.
        """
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
        self.update_status()  # the focused screen may have changed

    def focus_group(self, group: Group) -> None:
        """Focus the group's window.

        For an empty group, take keyboard focus off the other screen's window,
        like clicking the empty desktop.
        """
        win = group.current_window
        if win is not None:
            self.focus_window(win)
            return
        log.debug("focus: group %s is empty; focusing its desktop", group.name)
        self.focused = None
        screen = group.screen or self.current_screen
        self._current_screen = screen.index
        self._sticky_screen = screen.index
        self._sticky_since = time.monotonic()
        self._focus_desktop(screen)
        self.update_status()

    def _focus_desktop(self, screen: Screen) -> None:
        """Take keyboard focus off other groups' windows, for an empty group.

        With `click_desktop_on_empty_group`, by clicking the desktop of
        `screen`: Finder takes focus there, and the active menu bar (where new
        windows open) moves to that display. Else macintile takes the keyboard:
        typing goes nowhere, and the last app stays in front, as on an empty
        macOS Space.
        """
        if self.config.click_desktop_on_empty_group:
            desktop.focus(screen.frame, lambda: self._desktop_wanted(screen))
        else:
            skylight.focus_self()

    def _desktop_wanted(self, screen: Screen) -> bool:
        """Whether an empty group on `screen` still has focus.

        No window took it, and the screen still shows an empty group.
        """
        group = screen.group
        return (
            self.focused is None
            and self._current_screen == screen.index
            and (group is None or not group.windows)
        )

    def show_group(
        self, group: Group, screen: Screen | None = None, focus: bool = True
    ) -> None:
        """Show `group`; from another screen, the two screens swap groups.

        Args:
            group: The group to show.
            screen: Where. None: its affine screen, else the current one.
            focus: Focus its window afterwards.
        """
        target = screen or self._target_screen(group)
        if group.screen is not target:
            self._put_on_screen(group, target)
        self._current_screen = target.index
        if focus:
            self.focus_group(group)
        self.update_status()

    def _put_on_screen(self, group: Group, target: Screen) -> None:
        """Show `group` on `target`.

        If it was on another screen, the two screens swap groups; else
        `target`'s old group is hidden.
        """
        old = target.group
        if group.screen is not None:
            other = group.screen
            other.group = old
            if old is not None:
                old.move_to(other)
        elif old is not None:
            old.hide()
            old.screen = None
        target.group = group
        group.move_to(target)

    def move_window_to_group(
        self, win: Window, name: str, switch_group: bool = False
    ) -> None:
        """Move `win` to the group named `name`: `lazy.window.togroup(name)`.

        A window that floats, or goes to a group in the Floating layout, is
        taken to that group's screen; to a hidden group, it is hidden.

        Args:
            win: The window.
            name: The group's name. An unknown name does nothing.
            switch_group: Show that group and focus the window; else focus
                stays in the group it left.
        """
        target = self.groups_map.get(name)
        src = win.group
        if target is None or src is None or target is src:
            return
        floating = win in src.floating
        src.remove(win)
        target.add(win, floating=floating)
        if target.screen is None:
            self.hide_window(win, self.home_screen(target))
        elif target.unplaced(win) and (
            win.hidden or target.screen is not src.screen
        ):
            # no layout takes it to the screen its group is on; left here,
            # a later move puts it back in `src`
            self._float_onto(win, target.screen)
        if switch_group:
            self.show_group(target, focus=False)
            self.focus_window(win)
        else:
            self.focus_group(src)
        self.relayout()
        self.update_status()

    def _float_onto(self, win: Window, screen: Screen) -> None:
        """Bring a floating window onto `screen`.

        Back where it was if it is parked there, else centred, its size kept
        (cut to fit).
        """
        frame = win.ax.frame()
        if win.hidden or frame is None:
            self.restore_window(win, screen)
        elif not screen.rect.contains_point(*frame.center):
            r = screen.rect
            win.ax.set_frame(
                r.centered_size(min(frame.w, r.w), min(frame.h, r.h))
            )

    def toggle_floating(self, win: Window) -> None:
        """Float `win` (centred on its screen), or tile it again.

        Args:
            win: The window.
        """
        group = win.group
        if group is None:
            return
        make_floating = win not in group.floating
        group.set_floating(win, make_floating)
        if make_floating and group.screen is not None:
            self.place_window(win, group.screen.rect.centered(*FLOAT_SIZE))
            win.ax.raise_()
        group.layout_all()

    def toggle_fullscreen(self, win: Window) -> None:
        """Make `win` fill its screen, or put it back.

        A floating window goes back where it was.

        Args:
            win: The window.
        """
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
    # menu bar
    # ======================================================================

    def _sync_status_bar(self) -> None:
        """Add or remove the menu bar indicator, as the config says."""
        wanted = self.config.screen_indicator is not None
        if wanted and self._status is None:
            self._status = StatusBar(
                retile=self.retile,
                reload=self.reload_config,
                quit=self.shutdown,
            )
        elif not wanted and self._status is not None:
            self._status.remove()
            self._status = None

    def update_status(self) -> None:
        """Redraw what shows the state: the bars, the indicator, the border."""
        self._schedule_border()  # its group, layout or screen may have changed
        self._bars.schedule_redraw()
        ind = self.config.screen_indicator
        if self._status is not None and ind is not None and self.screens:
            focused = self.current_screen
            combined = format_status(self.screens, self.groups, ind, focused)
            # a display with a bar shows its groups there, not here (its
            # label would sit over the bar beside a camera notch)
            per_screen = [
                (
                    s.frame,
                    []
                    if s.bars
                    else screen_status(
                        s, self.screens, self.groups, ind, focused
                    ),
                )
                for s in self.screens
            ]
            self._status.set_text(combined, per_screen)

    # ======================================================================
    # the focused window's border
    # ======================================================================

    def _schedule_border(self) -> None:
        """Update the border once the current event is handled.

        So a burst of moves, or of focus changes, redraws it once.
        """
        if self._border is None or self._border_scheduled:
            return
        self._border_scheduled = True
        runloop.call_soon(self._run_border)

    def _run_border(self) -> None:
        self._border_scheduled = False
        try:
            self.update_border()
        except Exception:
            log.exception("updating the border failed")

    def update_border(self) -> None:
        """Outline the focused window, as its layout's border options say.

        Hide the outline when no shown window has focus.
        """
        if self._border is None:
            return
        win = self.current_window
        look = None
        if win is not None and win.group is not None and not win.hidden:
            look = win.group.border_of(win)
        frame = win.ax.frame() if win is not None and look else None
        wid = win.ax.wid if win is not None else None
        if self._stopped or look is None or frame is None or wid is None:
            self._border.hide()
            return
        width, rgba, radius = look
        if radius is None:  # the window's own
            radius = skylight.corner_radius(wid)
        if radius is None:
            radius = BORDER_RADIUS
        self._border.show(frame, wid, width, rgba, radius)


def _short_of(got: Rect, r: Rect) -> bool:
    """Whether a window came out smaller than `r`, or not at it.

    Larger is the app's minimum size, which `place_window` learns.
    """
    return (
        got.w < r.w - 1
        or got.h < r.h - 1
        or abs(got.x - r.x) > 1
        or abs(got.y - r.y) > 1
    )
