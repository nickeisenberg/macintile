"""The bar, like qtile's ``libqtile.bar``: ``bar.Bar(widgets, size)``.

``config`` holds ``Bar``, what a config writes; ``layout`` where the bar
and its widgets go; ``manager`` the bars at run time."""

from macintile.bar.config import Bar

__all__ = ["Bar"]
