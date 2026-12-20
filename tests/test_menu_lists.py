"""Ready-made menu lines (``macintile.popup.lists``): apps, folders,
recent items and files, windows; their icons."""

from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any, cast

import pytest

from macintile.popup import (
    Applications,
    Folder,
    Item,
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
