"""GroupBox: the groups, the shown one highlighted; click one to show it."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from macintile.options import check_number
from macintile.screen import affine_screen
from macintile.widget.base import (
    Context,
    Piece,
    Widget,
    colour_option,
    optional_colour,
)


class GroupBox(Widget):
    """Each group's label; clicking one shows that group.

    A clicked group shows on its own screen, else on this bar's.

    Args:
        active: The colour of groups with windows.
        inactive: The colour of empty groups.
        this_current_screen_border: The highlight of the group shown on this
            bar's screen, while that screen has focus.
        this_screen_border: The same while the screen doesn't have focus.
        other_screen_border: The highlight of a group shown on another screen.
        highlight_method: `"text"` colours the label, `"block"` fills behind
            it.
        block_highlight_text_color: With `"block"`, the colour of the
            highlighted label. None: as it would be.
        visible_groups: The names of the groups to show. None: those that
            belong on this screen (shown on it, or pinned to it by
            `screen_affinity`; groups without one belong on the main display).
        hide_unused: Leave out empty groups not shown anywhere.
        spacing: Room around each label, in points.
        **kwargs: The options every widget takes: see `Widget`.
    """

    def __init__(
        self,
        *,
        active: str = "#ffffff",
        inactive: str = "#666666",
        this_current_screen_border: str = "#215578",
        this_screen_border: str = "#215578",
        other_screen_border: str = "#404040",
        highlight_method: str = "block",
        block_highlight_text_color: str | None = None,
        visible_groups: Sequence[str] | None = None,
        hide_unused: bool = False,
        spacing: float = 4,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        name = type(self).__name__
        self.active = colour_option(name, "active", active)
        self.inactive = colour_option(name, "inactive", inactive)
        self.this_current_screen_border = colour_option(
            name, "this_current_screen_border", this_current_screen_border
        )
        self.this_screen_border = colour_option(
            name, "this_screen_border", this_screen_border
        )
        self.other_screen_border = colour_option(
            name, "other_screen_border", other_screen_border
        )
        if highlight_method not in ("text", "block"):
            raise ValueError(
                f"{name}: highlight_method must be 'text' or 'block', "
                f"not {highlight_method!r}"
            )
        self.highlight_method = highlight_method
        self.block_highlight_text_color = optional_colour(
            name, "block_highlight_text_color", block_highlight_text_color
        )
        self.visible_groups = (
            None
            if visible_groups is None
            else [str(g) for g in visible_groups]
        )
        self.hide_unused = hide_unused
        check_number(name, "spacing", spacing)
        self.spacing = spacing

    def _groups(self, ctx: Context) -> list[Any]:
        if self.visible_groups is not None:
            by_name = {g.name: g for g in ctx.groups}
            return [by_name[n] for n in self.visible_groups if n in by_name]
        out = []
        for g in ctx.groups:
            home = affine_screen(g, ctx.screens) or ctx.screens[0]
            if g.screen is ctx.screen or (
                g.screen is None and home is ctx.screen
            ):
                out.append(g)
        return out

    def pieces(self, ctx: Context) -> list[Piece]:
        out = []
        for g in self._groups(ctx):
            text_colour = self.active if g.windows else self.inactive
            if g.screen is ctx.screen:
                mark = (
                    self.this_current_screen_border
                    if ctx.screen is ctx.focused_screen
                    else self.this_screen_border
                )
            elif g.screen is not None:
                mark = self.other_screen_border
            else:
                if self.hide_unused and not g.windows:
                    continue
                mark = None
            if mark is None:
                piece = Piece(g.label, text_colour, None, g.name)
            elif self.highlight_method == "text":
                piece = Piece(g.label, mark, None, g.name)
            else:
                fg = self.block_highlight_text_color or text_colour
                piece = Piece(g.label, fg, mark, g.name)
            out.append(piece._replace(pad=self.spacing))
        return out

    def button_press(self, ctx: Context, key: Any, button: int) -> None:
        if button != 1 or key is None:
            return
        group = next((g for g in ctx.groups if g.name == key), None)
        if group is None:
            return
        target = affine_screen(group, ctx.screens) or ctx.screen
        ctx.wm.show_group(group, target)
