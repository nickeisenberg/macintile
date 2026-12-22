"""Ready-made menu lines (``macintile.popup.lists``): apps, folders,
recent items and files, windows; their icons."""

from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any, cast

import pytest

from macintile.config import Key
from macintile.lazy import lazy
from macintile.popup import (
    Applications,
    Folder,
    Item,
    Keys,
    RecentFiles,
    RecentItems,
    Separator,
    Submenu,
    Windows,
    bind,
    contents,
    given,
)
from macintile.widget.base import AppIcon, FileIcon, Picture


def make(root, *paths):
    for p in paths:
        full = os.path.join(root, p)
        if p.endswith("/"):
            os.makedirs(full, exist_ok=True)
        else:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "w").close()


def titles(lines):
    return [e.title if isinstance(e, (Item, Submenu)) else "-" for e in lines]


def test_applications_lists_folders_of_apps_then_apps(tmp_path):
    a, b = tmp_path / "Applications", tmp_path / "System"
    make(
        a,
        "Safari.app/",
        "zed.app/",
        "Utilities/Disk Utility.app/",
        "Helpers/readme.txt",  # no app inside: not a program group
        ".hidden.app/",
    )
    make(b, "Calculator.app/", "Utilities/Terminal.app/", "Safari.app/")
    lines = contents(Applications(str(a), str(b)))
    assert titles(lines) == ["Utilities", "Calculator", "Safari", "zed"]
    utilities = lines[0]
    assert isinstance(utilities, Submenu)
    # the same folder in both places: one submenu of both
    assert titles(contents(utilities.entries)) == [
        "Disk Utility",
        "Terminal",
    ]
    safari = lines[2]
    assert isinstance(safari, Item) and safari.action is not None
    assert safari.icon == FileIcon(str(a / "Safari.app"))  # its own icon


def test_folder_lists_its_folders_then_its_files(tmp_path):
    make(tmp_path, "b.txt", "A.md", "sub/c.txt", "Old.app/", ".git/")
    lines = contents(Folder(str(tmp_path)))
    assert titles(lines) == ["sub", "A.md", "b.txt", "Old.app"]
    sub = lines[0]
    assert isinstance(sub, Submenu)
    assert titles(contents(sub.entries)) == ["c.txt"]
    assert titles(contents(Folder(str(tmp_path / "missing")))) == ["(Empty)"]


def test_a_huge_folder_shows_what_fits_and_how_many_more(
    tmp_path, monkeypatch
):
    from macintile.popup import lists

    monkeypatch.setattr(lists, "FOLDER_LIMIT", 3)
    make(tmp_path, *(f"f{i}.txt" for i in range(5)))
    lines = contents(Folder(str(tmp_path)))
    assert titles(lines) == ["f0.txt", "f1.txt", "f2.txt", "-", "(2 more)"]


def test_an_icon_table_by_name_type_folder_and_the_rest(tmp_path):
    make(tmp_path, "notes.txt", "photo.png", "sub/x.txt", "Terminal.app/")
    folder = Picture("/i/folder.png")
    text = Picture("/i/text.png")
    dos = Picture("/i/dos.png")
    other = Picture("/i/file.png")
    table = {"folder": folder, ".txt": text, "Terminal.app": dos}
    icons = {
        e.title: e.icon
        for e in contents(Folder(str(tmp_path), icon=table))
        if isinstance(e, (Item, Submenu))
    }
    assert icons["sub"] == folder
    assert icons["notes.txt"] == text
    assert icons["Terminal.app"] == dos
    assert icons["photo.png"] == FileIcon(str(tmp_path / "photo.png"))
    rest = {**table, "*": other}
    (png,) = [
        e.icon
        for e in contents(Folder(str(tmp_path), icon=rest))
        if isinstance(e, Item) and e.title == "photo.png"
    ]
    assert png == other


def test_an_icon_function_and_its_failures(tmp_path):
    make(tmp_path, "a.txt", "b.txt")
    pic = Picture("/i/a.png")

    def choose(path):
        if path.endswith("a.txt"):
            return pic
        raise RuntimeError("bad")

    a, b = contents(Folder(str(tmp_path), icon=choose))
    assert isinstance(a, Item) and a.icon == pic
    assert isinstance(b, Item) and b.icon == FileIcon(str(tmp_path / "b.txt"))


def test_lists_check_their_options():
    with pytest.raises(ValueError, match="Folder: icon must be"):
        Folder("~", icon=cast(Any, {"folder": "folder.png"}))
    with pytest.raises(ValueError, match="RecentItems: kind"):
        RecentItems("servers")
    with pytest.raises(ValueError, match="RecentFiles: count"):
        RecentFiles(count=0)
    with pytest.raises(ValueError, match="RecentFiles: days"):
        RecentFiles(days=0)


def test_recent_items_and_files_come_from_macos(monkeypatch, tmp_path):
    from macintile.native import recent

    make(tmp_path, "notes.txt")
    notes = str(tmp_path / "notes.txt")
    kinds = []

    def shared_list(kind):
        kinds.append(kind)
        return ["/Applications/Safari.app", notes]

    monkeypatch.setattr(recent, "shared_list", shared_list)
    lines = contents(RecentItems("documents"))
    assert titles(lines) == ["Safari", "notes.txt"]
    assert kinds == ["Documents"]
    asked = []

    def changed_files(folders, days):
        asked.append((folders, days))
        return [f"/f{i}.txt" for i in range(20)]

    monkeypatch.setattr(recent, "changed_files", changed_files)
    lines = contents(RecentFiles("~/Documents", count=3, days=2))
    assert titles(lines) == ["f0.txt", "f1.txt", "f2.txt"]
    assert asked == [(("~/Documents",), 2)]


def test_changed_files_leaves_out_what_you_dont_work_on():
    from macintile.native.recent import _wanted

    library = "/Users/me/Library/"
    assert _wanted("/Users/me/notes.txt", library)
    assert not _wanted("/Users/me/Library/Caches/x", library)
    assert not _wanted("/Users/me/.config/x", library)
    assert not _wanted("/Users/me/p/__pycache__/a.pyc", library)
    assert not _wanted("/Users/me/P.photoslibrary/db/x", library)
    assert _wanted("/Users/me/Downloads/Setup.pkg", library)  # itself


def window(app, name, group):
    return SimpleNamespace(app=app, name=name, group=group)


def test_windows_by_group_and_picking_one_focuses_it():
    one = SimpleNamespace(label="1", windows=[], screen=object())
    two = SimpleNamespace(label="2", windows=[], screen=None)
    empty = SimpleNamespace(label="3", windows=[], screen=None)
    one.windows = [window("Safari", "Apple", one)]
    two.windows = [window("Terminal", "", two)]
    shown, focused, after = [], [], []
    two.toscreen = lambda: shown.append(two)
    wm = SimpleNamespace(
        groups=[one, two, empty],
        focus_window=focused.append,
        after_command=lambda: after.append(1),
    )
    lines = contents(given(Windows(), wm))
    assert titles(lines) == ["Group 1", "Apple", "-", "Group 2", "Terminal"]
    heading, apple = lines[0], lines[1]
    assert isinstance(heading, Item) and heading.action is None
    assert isinstance(apple, Item) and apple.icon == AppIcon("Safari")
    terminal = lines[4]
    assert isinstance(terminal, Item) and terminal.action is not None
    terminal.action()  # in a hidden group: shows it first
    assert shown == [two] and focused == [two.windows[0]] and after == [1]


def test_windows_in_a_submenu_get_the_window_manager():
    group = SimpleNamespace(label="1", windows=[], screen=object())
    group.windows = [window("Safari", "Apple", group)]
    wm = SimpleNamespace(groups=[group])
    (sub,) = bind([Submenu("Windows", Windows())], wm)
    assert isinstance(sub, Submenu)
    assert titles(contents(sub.entries)) == ["Group 1", "Apple"]
    # without one, its menu says it couldn't be made
    assert titles(contents(Windows())) == ["(Error)"]
    assert isinstance(Separator(), Separator)


# -- review fixes -------------------------------------------------------------


def test_a_link_to_a_folder_above_doesnt_loop(tmp_path):
    apps = tmp_path / "Applications"
    make(apps, "Tools/Thing.app/", "Safari.app/")
    os.symlink(apps, apps / "Tools" / "up")  # Tools/up -> Applications
    os.symlink(apps / "Tools", apps / "Tools" / "here")  # Tools/here -> Tools
    make(apps, "Empty/")
    os.symlink(apps, apps / "Empty" / "up")  # only a link: not followed
    lines = contents(Applications(str(apps)))
    assert titles(lines) == ["Tools", "Safari"]  # no endless search


def test_apps_are_looked_for_only_a_few_folders_deep(tmp_path):
    from macintile.popup import lists

    apps = tmp_path / "Applications"
    make(apps, "a/b/c/d/e/Deep.app/", "Shallow/Near.app/")
    lines = contents(Applications(str(apps)))
    assert lists.APP_DEPTH == 4
    assert titles(lines) == ["Shallow"]  # Deep.app is 6 folders down


def test_slow_lists_are_kept_a_few_seconds(monkeypatch):
    from macintile.native import recent
    from macintile.popup import lists

    searches = []
    monkeypatch.setattr(
        recent,
        "changed_files",
        lambda folders, days: searches.append(1) or ["/a.txt"],
    )
    clock = [100.0]
    monkeypatch.setattr(lists.time, "monotonic", lambda: clock[0])
    files = RecentFiles()
    contents(files)
    clock[0] += 2  # the pointer back over its line
    assert titles(contents(files)) == ["a.txt"]
    assert searches == [1]
    clock[0] += lists.KEEP + 1  # later: made afresh
    contents(files)
    assert searches == [1, 1]


def test_recent_files_searches_every_folder_at_once(monkeypatch):
    from macintile.native import recent

    runs = []

    def run(command, capture_output, timeout):
        runs.append(command)
        return SimpleNamespace(stdout=b"")

    monkeypatch.setattr(recent.subprocess, "run", run)
    recent.changed_files(["/a", "/b"], 7)
    ((command,),) = [runs]
    assert command[:6] == ["mdfind", "-0", "-onlyin", "/a", "-onlyin", "/b"]


def test_an_icon_that_isnt_a_picture_is_left_out(tmp_path, caplog):
    make(tmp_path, "a.txt")
    (line,) = contents(
        Folder(str(tmp_path), icon=cast(Any, lambda p: "a.png"))
    )
    assert isinstance(line, Item)
    assert line.icon == FileIcon(str(tmp_path / "a.txt"))  # the usual one
    assert "must be a Picture" in caplog.text
    # lines a function makes are checked as the menu opens
    (bad,) = contents(lambda: [Item("x", icon=cast(Any, "x.png"))])
    assert isinstance(bad, Item) and bad.icon is None


@pytest.mark.skipif(
    __import__("sys").platform != "darwin", reason="AppKit drawing"
)
def test_pixelated_drawing_sets_smoothing_back():
    import importlib

    from macintile.native import image
    from macintile.widget.base import Icon

    appkit: Any = importlib.import_module("AppKit")  # names not in typings
    high = appkit.NSImageInterpolationHigh
    canvas = appkit.NSImage.alloc().initWithSize_((32, 32))
    canvas.lockFocus()
    try:
        context = appkit.NSGraphicsContext.currentContext()
        context.setImageInterpolation_(high)
        image.draw(Icon("app", "Finder", 16, pixelated=True), 0, 0)
        assert context.imageInterpolation() == high
    finally:
        canvas.unlockFocus()


@pytest.mark.skipif(
    __import__("sys").platform != "darwin", reason="AppKit images"
)
def test_listed_icons_are_kept_within_a_limit(monkeypatch):
    from macintile.native import image
    from macintile.widget.base import Icon

    image.clear()
    monkeypatch.setattr(image, "LISTED_KEPT", 2)
    loads = []
    monkeypatch.setattr(
        image, "_load", lambda icon: loads.append(icon.value) or object()
    )
    for name in ("a", "b", "a", "c", "a", "b"):
        image.image(Icon("app", name, 16))
    # a kept (used lately), b dropped for c, then loaded again
    assert loads == ["a", "b", "c", "b"]
    assert len(image._listed) == 2
    # a file that isn't there: not remembered, so found once it is
    monkeypatch.setattr(image, "_load", lambda icon: None)
    assert image.image(Icon("path", "/gone.txt", 16)) is None
    monkeypatch.setattr(image, "_load", lambda icon: "found")
    assert image.image(Icon("path", "/gone.txt", 16)) == "found"
    image.clear()


# -- the hotkeys --------------------------------------------------------------


def key_wm(*keys):
    from macintile.confreader import build_keymap

    pressed: list[Any] = []
    keymap = build_keymap(list(keys))
    return SimpleNamespace(keymap=keymap, run_key=pressed.append), pressed


def test_keys_lists_the_hotkeys_and_presses_the_one_picked():
    def mine(wm):
        pass

    close = Key(["mod1", "shift"], "q", lazy.window.kill(), desc="Close it")
    wm, pressed = key_wm(
        Key(["mod1"], "f", lazy.spawn("a"), desc="An older one"),
        close,
        Key(["mod1"], "x", lazy.window.kill()),  # no desc: its command
        Key(["mod4"], "Return", mine),
        Key(["mod1"], "f", lazy.spawn("b"), desc="The later one"),
    )
    lines = cast(Any, contents(given(Keys(), wm)))
    assert [(e.title, e.shortcut) for e in lines] == [
        ("The later one", "\u2325F"),
        ("Close it", "\u2325\u21e7Q"),
        ("lazy.window.kill()", "\u2325X"),
        ("mine", "\u2318\u21a9"),
    ]
    lines[1].action()
    assert pressed == [close]


def test_keys_puts_many_alike_in_a_submenu():
    def go(n):
        return Key(["mod1"], str(n), lazy.spawn(""), desc=f"Go to group {n}")

    def focus(key):
        return Key(["control"], key, lazy.spawn(""), desc=f"Focus {key}")

    keys = [go(1), focus("h"), go(2), go(3), go(4), go(5), focus("l")]
    wm, _ = key_wm(*keys)
    lines = cast(Any, contents(given(Keys(), wm)))
    assert titles(lines) == ["Go to group", "Focus h", "Focus l"]
    assert titles(contents(lines[0].entries)) == [
        f"Go to group {n}" for n in range(1, 6)
    ]
