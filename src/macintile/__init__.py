"""macintile: a minimal, qtile-inspired tiling window manager for macOS."""

from macintile._version import installed as _installed
from macintile._version import version

__all__ = ["version"]

# The installed version; ``version()`` adds where a checkout is in git.
__version__ = _installed()
