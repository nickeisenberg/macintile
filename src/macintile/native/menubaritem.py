"""Other apps' items in the macOS menu bar, through Accessibility.

Apple calls them "menu extras".

Every app's items in the right of the menu bar are its "extras menu bar"
(`AXExtrasMenuBar`). Pressing one (`AXPress`) opens its menu or panel
as a click does, also while the menu bar is hidden, but under the item's
own place in the menu bar. To open it under the bar's widget instead
(`open_menu`):

- a standard menu can be read while closed (its items and their state),
  and an item of it pressed without opening it: macintile shows its own
  copy of the menu under the widget, and presses the item picked in the
  app's menu;
- an app that opens a panel of its own instead is pressed, and its
  panel, once it appears, moved under the widget. Control Center shows
  its panels (Wi-Fi, sound, ...) only while the menu bar is down: with it
  set to hide, a press while it is up opens a panel nobody sees, which
  the next press "closes". So the menu bar is brought down first (the
  pointer rests at the top edge a moment), and an item whose panel
  doesn't appear is pressed again. A second click on the widget closes
  the panel: Control Center closes it on any click outside it, the
  widget's too, so that click must not open it again
  (`closing_click`).

An item that opens a standard menu does not answer a press until the menu
closes, so a press waits only a moment (`PRESS_TIMEOUT`).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, NamedTuple

import ApplicationServices as AS
import objc
import Quartz
from AppKit import (
    NSControlStateValueOff,
    NSControlStateValueOn,
    NSMenu,
    NSMenuItem,
    NSObject,
    NSRunningApplication,
    NSWorkspace,
)

from macintile import popup
from macintile.geometry import Rect
from macintile.native import ax, runloop
from macintile.native.popup import menu_point
from macintile.popupstyle.base import opens_up

log = logging.getLogger(__name__)

EXTRAS_MENU_BAR = "AXExtrasMenuBar"
IDENTIFIER = "AXIdentifier"
MENU_BAR = "AXMenuBar"
CMD_CHAR = "AXMenuItemCmdChar"  # a menu item's shortcut key
CMD_KEY = "AXMenuItemCmdVirtualKey"
CMD_MODIFIERS = "AXMenuItemCmdModifiers"
NO_COMMAND = 8  # in CMD_MODIFIERS: the shortcut has no Command
MARK_CHAR = "AXMenuItemMarkChar"
PRESS_TIMEOUT = 0.05  # seconds
PANEL_WAIT = 1.5  # seconds to wait for an app's panel to appear
PANEL_POLL = 0.03
MENU_DEPTH = 4  # submenus deeper than this are left out
# AppMenu reads the front app's titles on the main thread: a healthy app
# answers in milliseconds, so a hung one is given up on sooner
TITLES_TIMEOUT = 0.2  # seconds

PANEL_WATCH = 0.05  # seconds between looks at a moved panel
PANEL_SETTLE = 0.6  # seconds an app may still be placing its new panel
JUST_CLOSED = 0.3  # seconds: a panel closed this recently, the click did it
CLOSE_DELAY = 0.15  # seconds the app gets to close its panel on a click


@dataclass
class _Panel:
    """A panel moved under a widget.

    Which item opened it, its window, where the app had it, where it goes, when
    it was last seen open, and the widget and display it goes under.
    """

    item: Any  # the item's identifier
    wid: int  # its window
    origin: tuple[float, float]
    target: tuple[float, float]
    seen: float
    placed: float = 0.0  # when it was moved there
    anchor: Rect | None = None
    frame: Rect | None = None


_moved: dict[int, _Panel] = {}  # by pid


def find(app: str, item: str | None = None) -> Any:
    """A menu bar item of a running app.

    Args:
        app: Its name, its executable's name or its bundle id.
        item: The item's identifier (e.g. `"com.apple.menuextra.wifi"`).
            None: the first.

    Returns:
        None if the app isn't running or has no such item.
    """
    for running in NSWorkspace.sharedWorkspace().runningApplications():
        if app not in _names(running):
            continue
        element = AS.AXUIElementCreateApplication(running.processIdentifier())
        AS.AXUIElementSetMessagingTimeout(element, ax.MESSAGING_TIMEOUT)
        bar = ax.get(element, EXTRAS_MENU_BAR)
        items = list(ax.get(bar, AS.kAXChildrenAttribute) or []) if bar else []
        if item is not None:
            items = [i for i in items if ax.get(i, IDENTIFIER) == item]
        if items:
            return items[0]
    return None


def apple_menu() -> Any:
    """The Apple menu.

    The first item of the front app's menu bar (every app's has it). None if no
    app is in front.
    """
    pid = ax.focused_app_pid()
    if pid is None:
        return None
    items = menu_bar_items(pid)
    return items[0] if items else None


def menu_bar_items(
    pid: int, timeout: float = ax.MESSAGING_TIMEOUT
) -> list[Any]:
    """The items of an app's menu bar.

    The one macOS shows while it is in front: the Apple menu, the app's own
    menu (its name), then File, Edit, ...

    Args:
        pid: The app.
        timeout: Seconds to wait for it to answer.

    Returns:
        [] if it has none, or doesn't answer in time.
    """
    app = AS.AXUIElementCreateApplication(pid)
    AS.AXUIElementSetMessagingTimeout(app, timeout)
    return list(ax.get(ax.get(app, MENU_BAR), AS.kAXChildrenAttribute) or [])


def front_pid() -> int | None:
    """The pid of the app whose menu bar macOS shows (the frontmost).

    None if there is none.
    """
    front = NSWorkspace.sharedWorkspace().frontmostApplication()
    return front.processIdentifier() if front is not None else None


def app_path(pid: int) -> str | None:
    """The path of a running app's .app, else of its executable.

    None if it isn't running, or has neither.
    """
    app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
    if app is None:
        return None
    url = app.bundleURL() or app.executableURL()
    return str(url.path()) if url is not None else None


def menu_titles(pid: int) -> list[str]:
    """The titles of an app's menu bar items, the Apple menu's first.

    The app's own menu (item 1) is titled with the app's name, else (some apps
    leave it empty) the running app's name.
    """
    items = menu_bar_items(pid, TITLES_TIMEOUT)
    return [_title(item, i, pid) for i, item in enumerate(items)]


def menu_bar_item(pid: int, index: int, title: str) -> Any:
    """The app's menu bar item at `index`, if it is still titled `title`.

    Else the first one that is (the app changed its menus since they were
    read); None if none is.
    """
    items = menu_bar_items(pid)
    if 0 <= index < len(items) and _title(items[index], index, pid) == title:
        return items[index]
    for i, item in enumerate(items):
        if _title(item, i, pid) == title:
            return item
    return None


def _title(item: Any, index: int, pid: int) -> str:
    """A menu bar item's title, as `menu_titles` gives it."""
    title = str(ax.get(item, AS.kAXTitleAttribute) or "")
    if index == 1 and not title:
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(
            pid
        )
        title = (app.localizedName() or "") if app is not None else ""
    return title


def _names(running: Any) -> set[str]:
    """What an app goes by.

    Its name, its executable's (some apps leave their name empty) and its
    bundle id.
    """
    names = {running.localizedName() or "", running.bundleIdentifier() or ""}
    exe = running.executableURL()
    if exe is not None:
        names.add(exe.lastPathComponent() or "")
    return names - {""}


def press(element: Any) -> bool:
    """Press a menu bar item, or an item of its menu.

    False if it is gone.
    """
    AS.AXUIElementSetMessagingTimeout(element, PRESS_TIMEOUT)
    err = AS.AXUIElementPerformAction(element, AS.kAXPressAction)
    AS.AXUIElementSetMessagingTimeout(element, ax.MESSAGING_TIMEOUT)
    # a standard menu answers only once closed: a timeout is a success
    ok = err in (AS.kAXErrorSuccess, AS.kAXErrorCannotComplete)
    if not ok:
        log.info("pressing a menu bar item failed: AX error %s", err)
    return ok


def open_menu(item: Any, anchor: Rect | None, frame: Rect | None) -> bool:
    """Open a menu bar item's menu.

    Args:
        item: The item.
        anchor: The widget to open under, in screen coordinates. None: where
            the app puts it.
        frame: The display `anchor` is on.

    Returns:
        False if the item is gone.
    """
    if anchor is None:
        return press(item)
    entries = read_menu(item)
    if entries:
        _popup(entries, anchor)
        return True
    pid = _pid(item)
    if pid is None:
        return press(item)
    panel = _moved.get(pid)
    is_open = panel is not None and _on_screen(panel.wid)
    what = closing_click(panel, ax.get(item, IDENTIFIER), is_open)
    if what == "closed":  # the app closed it on this click
        _moved.pop(pid, None)
    elif what == "close":  # unless the app closes it on this click itself
        runloop.call_later(CLOSE_DELAY, _close, pid, item)
    else:
        _put_back(pid)
        _open_panel(pid, item, anchor, frame)
    return True


# -- a standard menu, copied -------------------------------------------------


class Entry(NamedTuple):
    """An item of an app's menu: `element` is pressed when it is picked.

    A separator has no title and no element.
    """

    title: str
    enabled: bool
    checked: bool
    element: Any
    submenu: list[Entry]


def read_menu(item: Any, depth: int = 0) -> list[Entry]:
    """The items of a menu, read without opening it.

    Args:
        item: A menu bar item, or a menu item with a submenu.
        depth: How deep in submenus this is; deeper ones are left empty.

    Returns:
        [] for none: the app opens a panel, or builds its menu only when
        opened.
    """
    menus = [
        c
        for c in ax.get(item, AS.kAXChildrenAttribute) or []
        if ax.get(c, AS.kAXRoleAttribute) == "AXMenu"
    ]
    if not menus:
        return []
    out = []
    previous: tuple[Any, ...] | None = None  # the last item's shortcut
    for el in ax.get(menus[0], AS.kAXChildrenAttribute) or []:
        title = str(ax.get(el, AS.kAXTitleAttribute) or "")
        enabled = bool(ax.get(el, "AXEnabled"))
        if not title and not enabled:
            out.append(Entry("", False, False, None, []))  # a separator
            previous = None
            continue
        key = tuple(ax.get(el, a) for a in (CMD_CHAR, CMD_KEY))
        mods = ax.get(el, CMD_MODIFIERS) or 0
        if previous is not None and alternate(previous, (*key, mods)):
            continue  # shown only while Option is held: not in the copy
        previous = (*key, mods)
        sub = read_menu(el, depth + 1) if depth < MENU_DEPTH else []
        checked = bool(ax.get(el, MARK_CHAR))
        out.append(Entry(title, enabled, checked, el, sub))
    return _tidy(out)


def _tidy(entries: list[Entry]) -> list[Entry]:
    """Drop separators at either end, and two in a row.

    Left by the items taken out.
    """
    out: list[Entry] = []
    for e in entries:
        if e.element is None and (not out or out[-1].element is None):
            continue
        out.append(e)
    while out and out[-1].element is None:
        out.pop()
    return out


def alternate(previous: tuple[Any, ...], item: tuple[Any, ...]) -> bool:
    """Whether a menu item is the alternate of the one before it.

    Shown in its place while more modifiers are held: the same shortcut key (or
    none), with the other's modifiers and more. Each is (key char, virtual key,
    modifiers).

    Command is the odd one: Accessibility sets `NO_COMMAND` on an item
    whose modifiers leave it out, and reports an item without a shortcut
    as having none (0). So more modifiers past Command (Option, Shift,
    Control) make an alternate (Restart… / Restart). Command alone makes
    one only in the case macOS uses it for: two items without a shortcut,
    the first with exactly `NO_COMMAND` (8), the next with nothing (0),
    as Recent Items' "Alacritty" / "Show 'Alacritty' in Finder". (An
    item an app marks 8 for no reason, before an ordinary one, would
    hide that one: Accessibility gives no other way to tell, as both
    have no size or place while the menu is closed.)
    """
    if previous[:2] != item[:2] or previous[2] == item[2]:
        return False
    before, now = previous[2], item[2]
    if item[:2] == (None, None) and (before, now) == (NO_COMMAND, 0):
        return True
    rest_before, rest_now = before & ~NO_COMMAND, now & ~NO_COMMAND
    return rest_now != rest_before and rest_now & rest_before == rest_before


def popup_entries(entries: list[Entry]) -> list[popup.Entry]:
    """An app's menu as a widget popup's entries, to show in a popup style.

    Picking an item presses it in the app's menu. A disabled item is a greyed
    heading, and so is a submenu that couldn't be read (the app fills it in
    only when it opens, or it is too deep): pressing its line would open
    nothing.
    """
    out: list[popup.Entry] = []
    for e in entries:
        if e.element is None:
            out.append(popup.Separator())
        elif not e.enabled:
            out.append(popup.Item(e.title, None, e.checked))
        elif e.submenu:
            out.append(popup.Submenu(e.title, popup_entries(e.submenu)))
        elif has_submenu(e.element):
            out.append(popup.Item(e.title, None, e.checked))
        else:
            out.append(popup.Item(e.title, _presser(e), e.checked))
    return out


def has_submenu(element: Any) -> bool:
    """Whether a menu item opens a submenu."""
    return any(
        ax.get(c, AS.kAXRoleAttribute) == "AXMenu"
        for c in ax.get(element, AS.kAXChildrenAttribute) or []
    )


def _presser(entry: Entry) -> Any:
    def pick() -> None:
        log.debug("menu bar item: picked %r", entry.title)
        press(entry.element)

    return pick


class _MenuBarItemTarget(NSObject):
    def initWithEntries_(self, entries: list[Entry]) -> Any:
        self = objc.super(_MenuBarItemTarget, self).init()
        if self is None:
            return None
        self.entries = entries
        return self

    def pick_(self, sender: Any) -> None:
        entry = self.entries[sender.tag()]
        log.debug("menu bar item: picked %r", entry.title)
        press(entry.element)


def _ns_menu(entries: list[Entry], target: Any, flat: list[Entry]) -> Any:
    menu = NSMenu.alloc().init()
    menu.setAutoenablesItems_(False)
    for entry in entries:
        if entry.element is None:
            menu.addItem_(NSMenuItem.separatorItem())
            continue
        mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            entry.title, None if entry.submenu else "pick:", ""
        )
        mi.setEnabled_(entry.enabled)
        mi.setState_(
            NSControlStateValueOn if entry.checked else NSControlStateValueOff
        )
        if entry.submenu:
            mi.setSubmenu_(_ns_menu(entry.submenu, target, flat))
        else:
            mi.setTarget_(target)
            mi.setTag_(len(flat))
            flat.append(entry)
        menu.addItem_(mi)
    return menu


def _popup(entries: list[Entry], anchor: Rect) -> None:
    """Show the menu with its top-left at the widget's bottom-left.

    Over the widget if it doesn't fit under it. The picked item is pressed;
    this returns once the menu closes.
    """
    flat: list[Entry] = []
    target = _MenuBarItemTarget.alloc().initWithEntries_(flat)
    menu = _ns_menu(entries, target, flat)
    point = menu_point(menu, anchor)
    menu.popUpMenuPositioningItem_atLocation_inView_(None, point, None)


# -- a panel of the app's own, moved -----------------------------------------


def _pid(element: Any) -> int | None:
    err, pid = AS.AXUIElementGetPid(element, None)
    return pid if err == AS.kAXErrorSuccess else None


def _windows(pid: int) -> list[ax.AXWindow]:
    app = ax.AXApp(pid, None, None)
    return [ax.AXWindow(el, app) for el in app.window_elements() or []]


def _alpha(wid: int) -> float | None:
    """How opaque a window is; None if it isn't on screen.

    An app may keep a closed panel's window, off screen. Below 1: fading in or
    out.
    """
    infos = Quartz.CGWindowListCopyWindowInfo(
        Quartz.kCGWindowListOptionIncludingWindow, wid
    )
    for info in infos or ():
        if info.get("kCGWindowIsOnscreen"):
            return float(info.get("kCGWindowAlpha", 1.0))
    return None


def _on_screen(wid: int) -> bool:
    return _alpha(wid) is not None


def panel_position(
    panel: Rect, anchor: Rect, frame: Rect | None
) -> tuple[float, float]:
    """Where a panel goes.

    Its top-left under the widget's bottom-left (over the widget if it doesn't
    fit under it: a bottom bar), moved left if it would leave the display.
    """
    x, y = anchor.x, anchor.bottom
    if frame is not None:
        x = max(frame.x, min(x, frame.right - panel.w))
        if opens_up(panel.h, anchor, frame):
            y = anchor.y - panel.h
    return x, y


def closing_click(
    panel: _Panel | None, item: Any, is_open: bool, now: float | None = None
) -> str | None:
    """What a click on a widget does to the panel its item opened before.

    "close" it (still open), nothing as it is "closed" (the app closed it a
    moment ago: on this very click), or None: open it.
    """
    if panel is None or panel.item != item:
        return None
    if is_open:
        return "close"
    now = time.monotonic() if now is None else now
    return "closed" if now - panel.seen < JUST_CLOSED else None


# -- opening, closing --------------------------------------------------------


def _open_panel(pid: int, item: Any, anchor: Rect, frame: Rect | None) -> None:
    # what showed before (an app may keep its closed panel's window)
    before = {w.wid for w in _windows(pid) if w.wid and _on_screen(w.wid)}
    if press(item):
        _move_new_panel(pid, item, before, anchor, frame, 0.0)


def _move_new_panel(
    pid: int,
    item: Any,
    before: set[Any],
    anchor: Rect,
    frame: Rect | None,
    waited: float,
) -> None:
    """Move the window the press opened under the widget, once it is there.

    Give up at `PANEL_WAIT`.
    """
    for win in _windows(pid):
        if win.wid is None or win.wid in before or not _on_screen(win.wid):
            continue
        rect = win.frame()
        if rect is None:
            continue
        x, y = panel_position(rect, anchor, frame)
        now = time.monotonic()
        panel = _Panel(
            ax.get(item, IDENTIFIER),
            win.wid,
            (rect.x, rect.y),
            (x, y),
            now,
            now,
            anchor,
            frame,
        )
        _moved[pid] = panel
        win.move(x, y)
        log.debug("menu bar item: moved its panel to %s, %s", x, y)
        _watch(pid, panel, win)
        return
    if waited < PANEL_WAIT:
        runloop.call_later(
            PANEL_POLL,
            _move_new_panel,
            pid,
            item,
            before,
            anchor,
            frame,
            waited + PANEL_POLL,
        )


def follow(
    panel: _Panel, rect: Rect, now: float
) -> tuple[float, float] | None:
    """Where a moved panel, now at `rect`, goes back to.

    None: it is where it should be. An app puts its panel back under its menu
    bar item whenever it changes it (a VPN client's, on connecting), long after
    it appeared: that place is the app's own now (`origin`, for closing it),
    and the panel goes under the widget again, placed for its new width. Just
    after the panel appeared the app may still be placing it: that is not its
    place.
    """
    if panel.anchor is not None:
        panel.target = panel_position(rect, panel.anchor, panel.frame)
    if (rect.x, rect.y) == panel.target:
        return None
    if now - panel.placed >= PANEL_SETTLE:
        panel.origin = (rect.x, rect.y)
    return panel.target


def _watch(pid: int, panel: _Panel, win: ax.AXWindow) -> None:
    """Keep a moved panel under the widget until it closes.

    And note when it was last open.
    """
    if _moved.get(pid) is not panel or not _on_screen(panel.wid):
        return
    panel.seen = time.monotonic()
    rect = win.frame()
    target = follow(panel, rect, panel.seen) if rect is not None else None
    if target is not None:
        win.move(*target)
        log.debug("menu bar item: moved its panel back to %s, %s", *target)
    runloop.call_later(PANEL_WATCH, _watch, pid, panel, win)


def _close(pid: int, item: Any) -> None:
    """Close a moved panel the app left open.

    Back to its place (the app knows it by that), then a press. One fading out
    is being closed by the app (the click was outside it): a press would open
    it again.
    """
    panel = _moved.get(pid)
    alpha = _alpha(panel.wid) if panel is not None else None
    if alpha is None or alpha < 0.99:
        _moved.pop(pid, None)
        return
    _put_back(pid)
    press(item)


def _put_back(pid: int) -> None:
    """An app keeps track of its panel by where it put it.

    A panel we moved, still open, goes back there first, so a press closes it
    (rather than opening it there again).
    """
    panel = _moved.pop(pid, None)
    if panel is None:
        return
    for win in _windows(pid):
        if win.wid == panel.wid:
            win.move(*panel.origin)
