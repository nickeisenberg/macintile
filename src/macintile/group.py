"""Runtime groups (workspaces).

A group owns a set of windows and one instance of every configured layout. A
group is either shown on a screen or hidden (its windows parked off-screen).
All OS work goes through the window manager (`place_window`, `hide_window`,
`restore_window`, `raise_window`) so this module stays testable.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from macintile import color, config
from macintile.layout.base import Layout
from macintile.layout.floating import Floating

if TYPE_CHECKING:
    from macintile.screen import Screen


class Group:
    """A running group: its windows, its layouts, its focus history.

    Made from the config's `config.Group`. Shown on at most one screen at a
    time; the others' windows are parked off screen.
    """

    def __init__(
        self, wm: Any, spec: config.Group, layouts: Sequence[Layout]
    ) -> None:
        self.wm = wm
        self.name = spec.name
        self.label = spec.label or spec.name
        self.screen_affinity = spec.screen_affinity
        self.matches = list(spec.matches)
        self.layouts = [layout.clone() for layout in layouts]
        self.current_layout = 0
        if spec.layout is not None:
            names = [layout.name for layout in self.layouts]
            if spec.layout.lower() not in names:
                raise ValueError(
                    f"group {spec.name!r}: no layout named {spec.layout!r}"
                )
            self.current_layout = names.index(spec.layout.lower())
        self.windows: list[Any] = []
        self.floating: set[Any] = set()
        self.focus_history: list[Any] = []
        self.fullscreen: Any = None
        self.screen: Screen | None = None

    # -- state --------------------------------------------------------------

    @property
    def layout(self) -> Layout:
        return self.layouts[self.current_layout]

    @property
    def current_window(self) -> Any:
        """The window that should have focus when this group is shown.

        The last focused, or the layout's; with neither (only floating ones,
        none focused yet), the newest. None only for an empty group.
        """
        last = self.focus_history[-1] if self.focus_history else None
        if last is not None and (
            last in self.floating or last is self.fullscreen
        ):
            return last
        newest = self.windows[-1] if self.windows else None
        return self.layout.current_window or last or newest

    def unplaced(self, win: Any) -> bool:
        """Whether no layout says where `win` goes.

        It floats, or the group is in the Floating layout. It stays where it
        is, so it must be taken along when its group is on another screen.
        """
        return win in self.floating or isinstance(self.layout, Floating)

    def border_of(
        self, win: Any
    ) -> tuple[float, color.RGBA, float | None] | None:
        """The border of `win` when it has focus: (width, colour, radius).

        None for none; a radius of None is the window's own. A floating window
        takes the group's Floating layout's border, if it has one, like qtile's
        floating layout; a full-screen window has none.
        """
        if win not in self.windows or win is self.fullscreen:
            return None
        layout = self.layout
        if win in self.floating:
            layout = next(
                (lay for lay in self.layouts if isinstance(lay, Floating)),
                layout,
            )
        if layout.border_width <= 0:
            return None
        return (
            layout.border_width,
            color.parse(layout.border_focus),
            layout.border_radius,
        )

    def add(self, win: Any, floating: bool = False) -> None:
        """Add a window to the group.

        Args:
            win: The window.
            floating: Float it; else every layout of the group takes it.
        """
        win.group = self
        self.windows.append(win)
        if floating:
            self.floating.add(win)
        else:
            for layout in self.layouts:
                layout.add_client(win)

    def remove(self, win: Any) -> None:
        """Take a window out of the group and its layouts."""
        self.windows.remove(win)
        if win in self.floating:
            self.floating.discard(win)
        else:
            for layout in self.layouts:
                layout.remove(win)
        if win in self.focus_history:
            self.focus_history.remove(win)
        if self.fullscreen is win:
            self.fullscreen = None
        win.group = None

    def focus(self, win: Any) -> None:
        """Note that `win` has focus, in the history and the layouts."""
        if win not in self.windows:
            return
        if win in self.focus_history:
            self.focus_history.remove(win)
        self.focus_history.append(win)
        if win not in self.floating:
            for layout in self.layouts:
                layout.focus(win)

    def set_floating(self, win: Any, floating: bool) -> None:
        """Float `win` in this group, or tile it again.

        Args:
            win: The window.
            floating: True floats it; False hands it to the layouts.
        """
        if floating == (win in self.floating):
            return
        if floating:
            self.floating.add(win)
            for layout in self.layouts:
                layout.remove(win)
        else:
            self.floating.discard(win)
            for layout in self.layouts:
                layout.add_client(win)

    # -- geometry -----------------------------------------------------------

    def layout_all(self) -> None:
        """Place the windows as the current layout says.

        A second pass lets the layout share the space again when a window
        turned out to have a minimum size.
        """
        if self.screen is None:
            return
        rect = self.screen.rect
        placed = set()
        # a second pass when a window turned out to have a minimum size,
        # so the layout can share the space around it
        for _ in range(2):
            again = False
            for win, r in self.layout.arrange(rect):
                placed.add(win)
                if win is self.fullscreen:
                    continue
                if r is None:
                    self.wm.hide_window(win, self.screen)
                elif self.wm.place_window(win, r):
                    again = True
            if not again:
                break
        for win in self.windows:
            if win not in placed and win is not self.fullscreen and win.hidden:
                self.wm.restore_window(win, self.screen)
        if self.fullscreen is not None:
            self.wm.place_window(self.fullscreen, rect)
            self.wm.raise_window(self.fullscreen)

    def move_to(self, screen: Screen) -> None:
        """Show this group on `screen`, all its windows with it.

        Tiled ones laid out there, those no layout places taken to the same
        spot on it, hidden ones kept hidden.
        """
        old, self.screen = self.screen, screen
        if old is not None and old is not screen:
            for win in self.windows:
                if (
                    self.unplaced(win)
                    and not win.hidden
                    and win is not self.fullscreen
                ):
                    self.wm.carry_window(win, old, screen)
        self.layout_all()

    def hide(self) -> None:
        """Park the group's windows off its screen, as it stops being shown."""
        if self.screen is None:
            return
        for win in self.windows:
            self.wm.hide_window(win, self.screen)

    # -- commands (lazy.group...) -------------------------------------------

    def select(self, sel: str, key: Any) -> Any:
        """Resolve `lazy.group[...].layout`, `.window` or `.screen`."""
        if sel == "layout":
            return self.layout if key is None else self.layouts[key]
        if sel == "window":
            return self.current_window
        if sel == "screen":
            return self.screen
        return None

    def toscreen(self, screen: int | None = None) -> None:
        """Show this group (on its affine screen, else the current one)."""
        target = self.wm.screens[screen] if screen is not None else None
        self.wm.show_group(self, target)

    def next_layout(self) -> None:
        """Switch to the next layout: `lazy.next_layout()`."""
        self.set_layout((self.current_layout + 1) % len(self.layouts))

    def prev_layout(self) -> None:
        """Switch to the previous layout: `lazy.prev_layout()`."""
        self.set_layout((self.current_layout - 1) % len(self.layouts))

    def set_layout(self, index: int) -> None:
        """Switch to layout `index` of the config's `layouts`.

        Args:
            index: Its index, from 0.
        """
        self.current_layout = index
        last = self.focus_history[-1] if self.focus_history else None
        if last is not None and last not in self.floating:
            self.layout.focus(last)

    def __repr__(self) -> str:
        return f"<Group {self.name} {len(self.windows)} windows>"
