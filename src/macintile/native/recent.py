"""What was used lately.

The recent apps and documents macOS keeps (the Apple menu's Recent Items),
and files changed lately (Spotlight).

macOS keeps Recent Items in "shared file lists",
`com.apple.LSSharedFileList.Recent<Kind>.sfl2` (`.sfl3` from macOS 14) in
`~/Library/Application Support/com.apple.sharedfilelist/`: a keyed
archive whose items hold bookmarks to the files, newest first. The format
is undocumented: what can't be read is left out.
"""

from __future__ import annotations

import logging
import os
import subprocess
from collections.abc import Iterable

from AppKit import NSURL, NSData, NSKeyedUnarchiver

log = logging.getLogger(__name__)

LISTS = os.path.expanduser(
    "~/Library/Application Support/com.apple.sharedfilelist"
)
# NSURLBookmarkResolutionWithoutUI | WithoutMounting: never ask, never
# mount a server to find a file
RESOLVE = (1 << 8) | (1 << 9)
SPOTLIGHT_TIMEOUT = 2.0  # seconds
# folders whose insides are one thing to Finder (a Photos library, an
# app): their files are left out of recent files
PACKAGES = (
    ".app",
    ".bundle",
    ".framework",
    ".photoslibrary",
    ".musiclibrary",
    ".tvlibrary",
    ".xcodeproj",
    ".xcworkspace",
    ".pkg",
)
# folders of what tools make, not what you work on
MADE = ("__pycache__", "node_modules")


def shared_list(kind: str) -> list[str]:
    """The paths in one of macOS's recent lists, newest first.

    Only those still there.

    Args:
        kind: "Applications", "Documents" or "Servers".
    """
    found = [
        os.path.join(LISTS, f"com.apple.LSSharedFileList.Recent{kind}{ext}")
        for ext in (".sfl3", ".sfl2")
    ]
    found = [p for p in found if os.path.exists(p)]
    if not found:
        return []
    path = max(found, key=os.path.getmtime)  # the one macOS writes now
    try:
        data = NSData.dataWithContentsOfFile_(path)
        root = NSKeyedUnarchiver.unarchiveObjectWithData_(data)
        items = list(root["items"]) if root is not None else []
    except Exception:
        log.exception("could not read %s", path)
        return []
    out = []
    for item in items:
        bookmark = item.get("Bookmark")
        if bookmark is None:
            continue
        url, _stale, _error = (
            NSURL.URLByResolvingBookmarkData_options_relativeToURL_bookmarkDataIsStale_error_(
                bookmark, RESOLVE, None, None, None
            )
        )
        if url is None:  # moved away or deleted
            continue
        p = str(url.path())
        if os.path.exists(p) and p not in out:
            out.append(p)
    return out


def changed_files(folders: Iterable[str], days: float) -> list[str]:
    """Files in `folders` whose contents changed in the last `days` days.

    And below, newest first, by Spotlight: not folders, apps, hidden files,
    `~/Library`, nor files inside packages.
    """
    query = (
        f"kMDItemFSContentChangeDate >= $time.now(-{int(days * 86400)}) "
        '&& kMDItemContentTypeTree != "public.folder" '
        '&& kMDItemContentTypeTree != "com.apple.application-bundle"'
    )
    library = os.path.expanduser("~/Library") + os.sep
    command = ["mdfind", "-0"]
    for folder in folders:  # one search of them all: one time limit
        command += ["-onlyin", os.path.expanduser(folder)]
    try:
        done = subprocess.run(
            [*command, query], capture_output=True, timeout=SPOTLIGHT_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired):
        log.warning("Spotlight didn't answer in %ss", SPOTLIGHT_TIMEOUT)
        return []
    paths: list[str] = []
    for raw in done.stdout.split(b"\0"):
        p = raw.decode("utf-8", "replace")
        if p and p not in paths and _wanted(p, library):
            paths.append(p)
    stamped = []
    for p in paths:
        try:
            stamped.append((os.path.getmtime(p), p))
        except OSError:  # gone since Spotlight saw it
            continue
    return [p for _, p in sorted(stamped, reverse=True)]


def _wanted(path: str, library: str) -> bool:
    if path.startswith(library):
        return False
    parts = path.split(os.sep)
    if any(part.startswith(".") or part in MADE for part in parts):
        return False
    if any(part.endswith(".egg-info") for part in parts[:-1]):
        return False
    return not any(part.endswith(PACKAGES) for part in parts[:-1])
