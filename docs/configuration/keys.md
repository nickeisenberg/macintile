# Keys and commands

```python
from macintile.config import Key
from macintile.lazy import lazy

mod = "mod1"  # alt

keys = [
    Key([mod], "Return", lazy.spawn("open -a Terminal")),
    Key([mod, "shift"], "q", lazy.shutdown()),
    Key(["control"], "h", lazy.layout.left()),
]
```

## Default keys

`mod` is alt (`mod1`), as in qtile.

| Keys | Does |
| --- | --- |
| `ctrl+h/j/k/l` | focus left / down / up / right |
| `mod+ctrl+h/j/k/l` | move the window left / down / up / right |
| `mod+shift+h/j/k/l` | grow the window left / down / up / right |
| `mod+n` | reset sizes |
| `mod+s` | toggle the column between split and stacked |
| `mod+f` | toggle fullscreen (fills the screen; not a macOS fullscreen Space) |
| `mod+t` | toggle floating |
| `mod+q` | close the window |
| `mod+1`…`mod+0` | show group 1…10 |
| `mod+ctrl+1`…`0` | move the window to that group, and go there |
| `mod+Tab` | next layout (Columns → MonadTall → Floating) |
| `mod+Return` | terminal (Alacritty, else Ghostty, else Terminal) |
| `mod+b` | new browser window (Chrome, else Firefox, else Safari) |
| `mod+ctrl+r` | reload the config |
| `mod+shift+q` | quit macintile |

`ctrl+h/j/k/l` are taken from every app while macintile runs (ctrl-l no
longer clears a terminal, for one); bind something else if that bothers
you.

## Commands

A command is a `lazy` call, or any function that takes the window
manager.

| Command | Does |
| --- | --- |
| `lazy.layout.<cmd>()` | a command of the current layout: see [Layouts](layouts.md) |
| `lazy.window.kill()` | close the focused window |
| `lazy.window.toggle_floating()`, `.toggle_fullscreen()` | |
| `lazy.window.togroup("3", switch_group=False)` | move it to group 3 |
| `lazy.window.bring_to_front()` | |
| `lazy.group["3"].toscreen()` | show group 3 (on its pinned screen, if any) |
| `lazy.group.next_layout()`, `.prev_layout()` | the same as `lazy.next_layout()` |
| `lazy.screen.next_group()`, `.prev_group()` | cycle the groups that belong on this screen |
| `lazy.spawn("cmd")` | run a shell command (`open -a App` for apps) |
| `lazy.open_menu_bar_item("App", item=None)` | open an app's menu bar menu; `item`: which of its icons, by identifier (see [Menus and popups](menus.md#apps-that-live-in-the-menu-bar)) |
| `lazy.open_apple_menu()` | open the Apple menu (from a click in the bar, under the clicked widget) |
| `lazy.open_settings(page="")` | open System Settings at a page: `"wifi"`, `"bluetooth"`, `"sound"`, `"displays"`, `"focus"`, `"battery"`, `"control_center"`; `""` the app |
| `lazy.show_popup(entries, style=None, at=None, margin=10)` | open a [menu](menus.md#your-own-menus), e.g. `Keys()`, at the pointer; `at="center"`: in the middle of the display; `at="top_right"`, ...: in a corner, `margin` points from the edges; `at=(200, 100)`: there, from the display's top left |
| `lazy.toggle_menu_bar()` | hide the bars, to reach the system menu bar there; again to show them |
| `lazy.next_layout()`, `lazy.prev_layout()` | |
| `lazy.focus_screen(1)`, `lazy.next_screen()`, `lazy.prev_screen()` | |
| `lazy.reload_config()`, `lazy.retile()`, `lazy.shutdown()` | |
| `lazy.restart()` | restart macintile in place, code and config, like `macintile service restart`; the same groups stay shown and the same window focused; with a broken config it keeps running and shows a notification |
| `lazy.function(fn, *args)` | `fn(wm, *args)`; `wm` has qtile's `groups_map`, `current_group`, `current_window`, `screens`, ... |

## Reference

::: macintile.config.Key
