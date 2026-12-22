"""Macintile's version.

The installed one, and, run from a git checkout, the commit it is at.

The release number is written in one place, `pyproject.toml`, and
bumped by hand at a release, which is tagged `v<version>`. A
development version there ends in `.dev0`; from a checkout,
`version()` puts in its place the count of commits since the last
such tag, and adds the commit: `0.1.0.dev7+g2a75fe3`. Without git,
outside a checkout, or with no tag, the parts it cannot work out are
left out.

An install that is not a checkout (`pip install .`, or from a git URL)
shows the version its wheel was built at: the build (`setup.py`)
writes `from_git` into the wheel as `BUILT`.
"""

from __future__ import annotations

import functools
import importlib.metadata
import subprocess
from pathlib import Path

# Release tags: ``v0.1.0``.
TAG = "v"

# The package's folder, and the project's (the repository root) in a
# checkout (``src/macintile``).
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent

# In a built wheel: the version ``from_git`` gave at the build.
BUILT = "_built_version.txt"


def installed() -> str:
    """The version installed, from `pyproject.toml`.

    `unknown` when macintile is imported without being installed.
    """
    try:
        return importlib.metadata.version("macintile")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _git(*args: str) -> str | None:
    """What `git args` prints in the package's folder.

    None if it fails or git cannot be run.
    """
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=HERE,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def from_git(plain: str) -> str | None:
    """`plain` as a git checkout of macintile makes it.

    `0.1.0.dev0` becomes `0.1.0.dev7+g2a75fe3`; None when this is not a
    checkout.
    """
    # Only macintile's own checkout: an install in a .venv inside some
    # other repository is not tracked by it.
    if _git("ls-files", "--error-unmatch", "__init__.py") is None:
        return None
    head = _git("rev-parse", "--short", "HEAD")
    if not head:
        return None
    shown = plain
    tag = _git("describe", "--tags", "--abbrev=0", "--match", f"{TAG}[0-9]*")
    if tag and plain.endswith(".dev0"):
        count = _git("rev-list", "--count", f"{tag}..HEAD", "--", str(PROJECT))
        if count and count.isdigit():
            shown = f"{plain.removesuffix('0')}{count}"
    return f"{shown}+g{head}"


def built() -> str | None:
    """The version recorded when this wheel was built, if it was."""
    try:
        return (HERE / BUILT).read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


@functools.cache
def version() -> str:
    """The version to show.

    From git, run from a checkout (so `-e` is always current); else the one
    this wheel was built at; else `installed()`.
    """
    plain = installed()
    return from_git(plain) or built() or plain
