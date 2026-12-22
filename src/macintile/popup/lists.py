"""Ready-made lines for a menu, made as it opens.

Put one where a list of lines goes, `Menu(entries=AppleMenu())` or
`Submenu("Programs", Applications())`.

Each is a function that returns the lines, so it reads the Mac afresh
each time its menu opens. They reach macOS only when called, so a
config can make them where AppKit isn't loaded.

Each line gets the icon Finder shows for it (an app's own, a folder's, a
document's). `icon=` changes them: a table,

```python
{"folder": Picture("folder.png"),   # every folder
 "Terminal": Picture("dos.png"),    # by name (an app's, without .app)
 ".txt": Picture("text.png"),       # by file type
 "*": Picture("file.png")}          # everything else
```

or a function given each path, returning a picture (None: the usual
icon).
"""

from __future__ import annotations

import logging
import os
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Mapping
from functools import partial
from typing import TYPE_CHECKING, Any, TypeAlias

from macintile.keys import shortcut
from macintile.lazy import LazyCall
from macintile.popup.entries import Entry, Item, Separator, Submenu

if TYPE_CHECKING:
    from macintile.config import Key
    from macintile.widget.base import Picture

log = logging.getLogger(__name__)

Lines = Callable[..., list[Entry]]
Icons: TypeAlias = "Mapping[str, Picture] | Callable[[str], Picture | None]"
FOLDER_LIMIT = 300  # lines a folder's menu shows at most
APP_DEPTH = 4  # folders deep an app is looked for, to make a program group
ALIKE = 5  # hotkeys that differ in the last word, to make a submenu
KEEP = 5.0  # seconds a slow list's lines are kept (hovering back and forth)


def needs_wm(fn: Lines) -> Lines:
    """Mark lines that need the window manager.

    `wm.show_popup` (and `bind`, for a submenu's) pass it to them.
    """
    fn.needs_wm = True  # type: ignore[attr-defined]
    return fn


def AppleMenu() -> Lines:
    """The Apple menu: About This Mac, System Settings, Sleep, ...

    Copied from the app in front, whose menu bar has it: picking a line presses
    it in the real menu.
    """

    def lines() -> list[Entry]:
        from macintile.native import menubaritem

        item = menubaritem.apple_menu()
        if item is None:  # no app in front
            return []
        return menubaritem.popup_entries(menubaritem.read_menu(item))

    return lines


def Applications(*folders: str, icon: Icons | None = None) -> Lines:
    """Your apps, by name; picking one opens it.

    Each folder of them (Utilities, ...) is a submenu, first.

    Args:
        *folders: Where the apps are. None given: /Applications, the system's
            apps and ~/Applications, together.
        icon: Changes the lines' icons, Finder's by default: a table
            (`{"folder": ..., "Terminal": ..., ".txt": ..., "*": ...}`: every
            folder; by name, an app's without `.app`; by file type; everything
            else) or a function given each path that returns a picture (None:
            the usual icon). See the module's docstring.
    """
    folders = folders or (
        "/Applications",
        "/System/Applications",
        "~/Applications",
    )
    _check_icons("Applications", icon)

    @_kept
    def lines() -> list[Entry]:
        apps: dict[str, str] = {}
        subfolders: dict[str, list[str]] = {}
        for folder in folders:
            for name, path in _listing(folder):
                if name.endswith(".app"):
                    apps.setdefault(name[:-4], path)
                elif os.path.isdir(path):  # same name: one submenu
                    subfolders.setdefault(name, []).append(path)
        out: list[Entry] = [
            Submenu(
                name,
                Applications(*paths, icon=icon),
                icon=_icon(icon, paths[0], name, folder=True),
            )
            for name, paths in sorted(subfolders.items(), key=_by_name)
            if any(_has_apps(p) for p in paths)
        ]
        out += [
            Item(name, _opener(path), icon=_icon(icon, path, name))
            for name, path in sorted(apps.items(), key=_by_name)
        ]
        return out

    return lines


def Folder(path: str, *, icon: Icons | None = None) -> Lines:
    """A folder's files; picking one opens it, as a double-click in Finder.

    Its folders come first, each a submenu of its own.

    Args:
        path: The folder. `~` is expanded.
        icon: Changes the lines' icons, Finder's by default: a table
            (`{"folder": ..., "Terminal": ..., ".txt": ..., "*": ...}`: every
            folder; by name, an app's without `.app`; by file type; everything
            else) or a function given each path that returns a picture (None:
            the usual icon). See the module's docstring.
    """
    _check_icons("Folder", icon)

    def lines() -> list[Entry]:
        listing = sorted(_listing(path), key=_by_name)
        out: list[Entry] = []
        for name, p in listing:
            if os.path.isdir(p) and not _is_package(name):
                out.append(
                    Submenu(
                        name,
                        Folder(p, icon=icon),
                        icon=_icon(icon, p, name, folder=True),
                    )
                )
        for name, p in listing:
            if not os.path.isdir(p) or _is_package(name):
                out.append(Item(name, _opener(p), icon=_icon(icon, p, name)))
        if len(out) > FOLDER_LIMIT:
            more = len(out) - FOLDER_LIMIT
            out = [*out[:FOLDER_LIMIT], Separator(), Item(f"({more} more)")]
        return out

    return lines


def RecentItems(
    kind: str = "applications", *, icon: Icons | None = None
) -> Lines:
    """The recent apps or documents macOS keeps, newest first.

    As the Apple menu's Recent Items lists them. Picking one opens it.

    Args:
        kind: "applications" or "documents".
        icon: Changes the lines' icons, Finder's by default: a table
            (`{"folder": ..., "Terminal": ..., ".txt": ..., "*": ...}`: every
            folder; by name, an app's without `.app`; by file type; everything
            else) or a function given each path that returns a picture (None:
            the usual icon). See the module's docstring.
    """
    kinds = {"applications": "Applications", "documents": "Documents"}
    if kind not in kinds:
        raise ValueError(
            f"RecentItems: kind must be 'applications' or 'documents', "
            f"not {kind!r}"
        )
    _check_icons("RecentItems", icon)

    def lines() -> list[Entry]:
        from macintile.native import recent

        return [
            Item(_title(p), _opener(p), icon=_icon(icon, p, _title(p)))
            for p in recent.shared_list(kinds[kind])
        ]

    return lines


def RecentFiles(
    *folders: str,
    count: int = 15,
    days: float = 7,
    icon: Icons | None = None,
) -> Lines:
    """The files you changed lately, newest first; picking one opens it.

    Found by Spotlight. Edits from any app count, a terminal's too; hidden
    files, ~/Library and what is inside packages (a Photos library) don't.

    Args:
        *folders: Where to look. None given: your home folder.
        count: How many to list.
        days: How far back, in days.
        icon: Changes the lines' icons, Finder's by default: a table
            (`{"folder": ..., "Terminal": ..., ".txt": ..., "*": ...}`: every
            folder; by name, an app's without `.app`; by file type; everything
            else) or a function given each path that returns a picture (None:
            the usual icon). See the module's docstring.
    """
    folders = folders or ("~",)
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError(f"RecentFiles: count must be 1 or more: {count!r}")
    if (
        isinstance(days, bool)
        or not isinstance(days, (int, float))
        or days <= 0
    ):
        raise ValueError(f"RecentFiles: days must be above 0: {days!r}")
    _check_icons("RecentFiles", icon)

    @_kept
    def lines() -> list[Entry]:
        from macintile.native import recent

        return [
            Item(_title(p), _opener(p), icon=_icon(icon, p, _title(p)))
            for p in recent.changed_files(folders, days)[:count]
        ]

    return lines


def Windows(*, icon: Icons | None = None) -> Lines:
    """The open windows, by group; picking one shows its group and focuses it.

    A greyed heading for each group that has any, then its windows, each with
    its app's icon.

    Args:
        icon: Changes the icons, as for `Applications`; the table is by app
            name.
    """
    _check_icons("Windows", icon)

    @needs_wm
    def lines(wm: Any) -> list[Entry]:
        out: list[Entry] = []
        for group in wm.groups:
            if not group.windows:
                continue
            if out:
                out.append(Separator())
            out.append(Item(f"Group {group.label}"))
            for win in group.windows:
                app = win.app
                title = win.name or app
                out.append(
                    Item(
                        title,
                        _focuser(wm, win),
                        icon=_app_icon(icon, app),
                    )
                )
        return out

    return lines


def Keys() -> Lines:
    """Your hotkeys, by what they do (their `desc`); picking one presses it.

    Those that differ only in their last word (`Go to group 1`, `Go to group
    2`, ...) are together in a submenu, when there are more than four.

    Example:
        `Key([mod], "slash", lazy.show_popup(Keys()), desc="Show the keys")`
    """

    @needs_wm
    def lines(wm: Any) -> list[Entry]:
        # as the keys are matched: a key given twice is there once
        keys = [(_what(key), key) for key in wm.keymap.values()]
        alike = Counter(_but_last(what) for what, _ in keys)
        out: list[Entry] = []
        submenus: dict[str, list[Entry]] = {}
        for what, key in keys:
            item = Item(
                what,
                partial(wm.run_key, key),
                shortcut=shortcut(key.modifiers, key.key),
            )
            start = _but_last(what)
            if not start or alike[start] < ALIKE:
                out.append(item)
                continue
            if start not in submenus:
                submenus[start] = []
                out.append(Submenu(start, submenus[start]))
            submenus[start].append(item)
        return out

    return lines


# -- helpers --------------------------------------------------------------


def _what(key: Key) -> str:
    """What a key does: its `desc`, else its command."""
    if key.desc:
        return key.desc
    if not key.commands:
        return ""
    command = key.commands[0]
    if isinstance(command, LazyCall):
        return repr(command)
    return str(getattr(command, "__name__", command))


def _but_last(what: str) -> str:
    """`what` without its last word."""
    return what.rpartition(" ")[0]


def _listing(folder: str) -> list[tuple[str, str]]:
    """(name, path) of a folder's visible files; none if it can't be read."""
    folder = os.path.expanduser(folder)
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return [
        (n, os.path.join(folder, n)) for n in names if not n.startswith(".")
    ]


def _by_name(pair: tuple[str, Any]) -> str:
    return pair[0].casefold()


def _has_apps(folder: str, depth: int = APP_DEPTH) -> bool:
    """Whether a folder holds an app, here or up to `depth` folders deeper.

    A folder of helpers' files isn't a program group. Linked folders aren't
    followed: a link to a folder above would never end.
    """
    for name, path in _listing(folder):
        if name.endswith(".app"):
            return True
        if (
            depth > 1
            and os.path.isdir(path)
            and not os.path.islink(path)
            and _has_apps(path, depth - 1)
        ):
            return True
    return False


def _kept(make: Callable[[], list[Entry]]) -> Callable[[], list[Entry]]:
    """`make`, its lines kept `KEEP` seconds.

    A menu opened again soon (the pointer passing over its line) isn't made
    again.
    """
    made: list[Entry] | None = None
    when = 0.0

    def lines() -> list[Entry]:
        nonlocal made, when
        now = time.monotonic()
        if made is None or now - when > KEEP:
            made, when = make(), now
        return list(made)

    return lines


def _is_package(name: str) -> bool:
    """A folder Finder opens as one thing (an app, a Photos library)."""
    from macintile.native.recent import PACKAGES

    return name.endswith(PACKAGES)


def _title(path: str) -> str:
    name = os.path.basename(path.rstrip("/"))
    return name[:-4] if name.endswith(".app") else name


def _opener(path: str) -> Callable[[], None]:
    def open_it() -> None:
        subprocess.Popen(
            ["open", path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    return open_it


def _focuser(wm: Any, win: Any) -> Callable[[], None]:
    def focus() -> None:
        group = win.group
        if group is None:  # closed since the menu opened
            return
        if group.screen is None:
            group.toscreen()
        wm.focus_window(win)
        wm.after_command()

    return focus


def _check_icons(owner: str, icon: object) -> None:
    from macintile.widget.base import Picture

    if icon is None or callable(icon):
        return
    if not isinstance(icon, Mapping) or not all(
        isinstance(k, str) and isinstance(v, Picture) for k, v in icon.items()
    ):
        raise ValueError(
            f"{owner}: icon must be a table of names to pictures "
            '({"folder": Picture(...), ".txt": ...}) or a function, '
            f"not {icon!r}"
        )


def _icon(
    icon: Icons | None, path: str, name: str, folder: bool = False
) -> Picture:
    """The picture for a path.

    Args:
        icon: The table or function to look in (by name, then file type,
            "folder", "*"). Nothing found there: Finder's icon.
        path: The file or folder.
        name: Its name, as the table has it.
        folder: Whether it is a folder.
    """
    from macintile.widget.base import FileIcon

    chosen = None
    if callable(icon):
        try:
            chosen = icon(path)
        except Exception:
            log.exception("an icon function failed for %s", path)
    elif icon is not None:
        ext = os.path.splitext(path.rstrip("/"))[1].lower()
        for key in (name, ext if ext else None, "folder" if folder else None):
            if key is not None and key in icon:
                chosen = icon[key]
                break
        else:
            chosen = icon.get("*")
    return _picture(chosen, path) or FileIcon(path)


def _app_icon(icon: Icons | None, app: str) -> Picture | None:
    """An app's picture, by its name: from `icon`, else its own."""
    from macintile.widget.base import AppIcon

    chosen = None
    if callable(icon):
        try:
            chosen = icon(app)
        except Exception:
            log.exception("an icon function failed for %s", app)
    elif icon is not None:
        chosen = icon.get(app, icon.get("*"))
    found = _picture(chosen, app)
    if found is not None:
        return found
    return AppIcon(app) if app else None


def _picture(chosen: object, what: str) -> Picture | None:
    """What an `icon=` table or function chose, if it is a picture.

    Anything else is logged and the usual icon used.
    """
    from macintile.widget.base import Picture

    if chosen is None or isinstance(chosen, Picture):
        return chosen
    log.error(
        "icon for %s must be a Picture, AppIcon, FileIcon or Symbol, not %r",
        what,
        chosen,
    )
    return None
