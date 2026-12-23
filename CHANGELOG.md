macintile master branch:

macintile 0.10.0, released 2026-12-22:
    * features
      - `Keys()` in `macintile.popup`: a menu of your hotkeys, each with what
        it does (its `desc`); picking one presses it. `alt+/` opens it in the
        default config and the examples: `lazy.show_popup(Keys())`
      - `show_popup` has `at`, where the menu opens: `"center"`; a corner,
        `"top_left"`, `"top_right"`, `"bot_left"` or `"bot_right"`, `margin`
        points from the edges (10); or `(x, y)` from the display's top left.
        Without it, at the pointer as before. The key that opened a menu
        closes it when pressed again
      - a menu's `Item` has a `shortcut`, shown at the right of its line
    * bugfixes
      - a standard macOS menu opened at the pointer moves up to fit, in place
        of being cut short near the bottom of the display

macintile 0.9.1, released 2026-12-22:
    * bugfixes
      - no thin seam of the bar's colour where a powerline's arrow meets its
        widget's background: widgets start and end on whole points
      - a config reload also reads again the helper modules in a folder
        without an `__init__.py`
      - a popup with no border (`FlatStyle`) keeps some room over its first
        line and under its last, in place of its text touching the bar
      - a standard macOS menu opens right under its bar (or over a bottom
        one), not over the bar's last 5 points
      - `AppName` and `AppMenu` show an app that is slow to start within a
        second or two, not after 30; an app that stays slow is still left
        alone, with the menus it had
    * changes
      - the example configs start with the bar, then the rest, which is
        the same in each; `no_macintile_bar` is gone: it was the default
        config. The docs show how to split a config into files
      - a `floating` example, in place of `simple`: one floating bar with
        rounded ends and a thin outline; `powerline`'s bar is at the bottom
      - a `macos` example: a see-through bar like the macOS menu bar's
      - `ControlCenter`'s `text` can be a `Picture` or a `Text`, or a list of
        them, as `AppleLogo`'s

macintile 0.9.0, released 2026-12-21:
    * features
      - `widget.AppName`: the front app's name, its own menu (About,
        Settings, Hide, Quit) on a click; `bold` (as macOS shows it, the
        default) and `icon` (`True`: the app's own; a table: pictures of
        yours by the app's name), so it can stand apart from the app's
        other menus, as Mac OS 9's at the right of the bar
    * changes
      - `AppMenu` shows the app's menus only (File, Edit, View, ...):
        its name is `AppName`'s. For the macOS menu bar's, put the two
        side by side: `AppName(), AppMenu()`. `show_app_name` is gone
      - `AppName` and `AppMenu` read the front app's menu bar once
        between them

macintile 0.8.1, released 2026-12-21:
    * features
      - a documentation site, https://nickeisenberg.github.io/macintile/:
        Getting started, Configuration (each topic explained, then its
        options, generated from the code) and Examples; `master` follows
        the master branch, and each release from now on keeps a snapshot
      - example configs to copy, in `config_examples/`:
        `no_macintile_bar`, `simple`, `pills`, `powerline`,
        `menus_and_icons`
    * changes
      - the README is short, and points to the docs
      - every docstring is in Google style, with `Args:` sections for
        each option, which the docs show as tables

macintile 0.8.0, released 2026-12-21:
    * features
      - `widget.Image`: a picture in the bar, as qtile's `Image`: an
        image file (`filename`), an app's own colour icon (`app`, by
        name, bundle id or path) or an SF Symbol (`symbol`); with
        `mouse_callbacks` it is a button, e.g. a quick-launch icon
      - `Label`: wherever a widget shows something, it takes a string,
        a `Text` (its own colours) or a new `Picture` (an image file,
        `size`, `alpha`), drawn where its field is in `format`:
        `Battery`'s `*_char` and `icons`, `Volume`'s and `Wlan`'s
        `icons` and messages, `VPN`'s `text` and `disconnected_text` (a
        `Picture` faded while off), `TextBox` and `AppleLogo` (a
        `Label` or a list of them: `[Picture("flag.png"), " Start"]`),
        and what a `GenPollText` function returns
      - `thresholds` for `Battery`, `Volume` and `Wlan`: where each of
        `icons` but the first starts (`icons=[low, ok],
        thresholds=[0.1]`), in place of equal slices
      - `widget.Menu`: a button that opens a menu of your own:
        `Item`, `Submenu` and `Separator` from `macintile.popup`; an
        `Item`'s action may be a lazy command
      - ready-made menu lines, made as the menu opens: `AppleMenu()`,
        `Applications()`, `Folder(path)`, `RecentItems(kind)`,
        `RecentFiles()`, `Windows()`; each line with the icon Finder
        shows for it, or one of yours (`icon=`, a table or a function)
      - menu lines have an `icon`; `RetroStyle`'s `icon_size` (two
        numbers: the menu's and its submenus'); the macOS menu shows
        them too
      - `AppIcon`, `FileIcon` and `Symbol`: pictures of an app, a
        file's Finder icon and an SF Symbol, wherever a `Picture` goes;
        `pixelated=True` keeps pixel art sharp
      - a `Submenu` takes a function in place of its list of lines,
        called each time the submenu opens. A menu with nothing in it
        shows a greyed "(Empty)" line; a function that fails, a greyed
        "(Error)" line (the error is logged)
    * changes
      - `AppleLogo` is a `Menu` of `AppleMenu()`: a click shows the
        Apple menu through `wm.show_popup`, like any menu
      - `macintile.popup` is a package (`entries`, `lists`); imports
        from `macintile.popup` are unchanged
      - `Battery`'s `low_percentage` and `low_foreground` are gone: for a
        low warning, give `icons` a `Text` in its own colour (or a
        `Picture`) below a `thresholds` value
      - `VPN`'s `connected_foreground` and `disconnected_foreground` are
        gone: give `text` and `disconnected_text` as `Text` in their
        colours. Without a `disconnected_text`, a VPN that is off shows
        `text` faded (text or picture), no longer red
      - a relative path to a picture (`Picture`, `Image`) or a
        `wallpaper` is from the config's folder, not from wherever
        macintile was started
    * bugfixes
      - a config reload reads pictures again, so an image file changed
        or made since (one that was missing) shows, without a restart
      - a widget's backgrounds (a GroupBox's highlighted group, a
        `Text`'s `background`, the widget's own) keep inside its `Pill`
        or `Border` (a grouped one's whole run), as they keep to a
        floating bar's shape, instead of running the bar's full height
        past the pill's edge. A decoration says where its content goes
        with `area(box)`; `Underline` and `Powerline` keep nothing in
      - a submenu of a menu on a bottom bar (e.g. the Apple menu's
        Recent Items) opens up from its line, as the menu does, and
        stays off the bar, instead of hanging down to the display's
        bottom edge
      - when two screens trade groups (a group shown on the other
        screen, with no `screen_affinity`), its floating windows go
        with it, to the same spot on the new screen, instead of staying
        behind and joining the other group
      - a parked floating window keeps its size when its group is shown
        on another screen (one with no `screen_affinity`): it goes to
        the same spot there, or centred if its display is gone, instead
        of being made 60% x 70% of the screen; quitting or restarting
        puts parked windows back on the display they were on
      - a widget or decoration of your own that fails while the bar is
        drawn no longer stops macintile from starting, leaves a config
        reload half applied, or stops the bars updating: it is logged,
        and the other bars are still drawn
      - `macintile check` no longer fails because the terminal it runs in
        has no Accessibility permission while macintile is running (from
        the login service, which has its own)
      - programs started from a macintile that the login service runs no
        longer inherit `MACINTILE_AT_LOGIN`: in a terminal opened from a
        key, `macintile` named the wrong app to grant the permission to
      - `macintile check` (and starting, and a reload) reports a bad
        `font`, `fontsize`, `padding`, `update_interval`, GroupBox
        `spacing`, `screen_affinity` or `float_rules`; it said OK, and
        the bar, the tiling or macintile itself then failed
      - `lazy.restart()` with a broken config keeps macintile running,
        as qtile does, instead of stopping it for a new one that can't
        start; a notification says what is wrong, also when a reload
        fails (it was only in the log)
      - with a broken config, macintile starts with the default one, as
        qtile does, and a notification says what is wrong; it didn't
        start, and the login service tried again every 10 seconds. Fix
        the config and reload
      - why macintile didn't start is in macintile.log; under the login
        service it was only in launchd.log, which is no longer used: run
        `macintile service enable` again, then delete it
      - an app that hangs keeps its windows' places: macintile took no
        answer for no windows, gave their room to the others, and didn't
        tile them again once the app was back. It is now asked again
        every 2 seconds until it answers
      - an app slow to start is tiled once it is ready: after about 5
        seconds without an answer it was ignored until it was opened
        again. While it starts, typing (in any app) no longer lags:
        macintile waited up to a second for it, 20 times
      - a new floating window, or one in a group in the Floating layout,
        opens on its group's screen: from an empty group, or matched to
        a group on another screen, it stayed on the display where macOS
        opened it, and could join the group shown there
      - a release runs the tests on macOS before it publishes to PyPI;
        it published whatever was tagged
      - a config reload reads the config's own helper modules (files it
        imports from its folder) again; the copy imported first was kept
        until a restart
      - closing the terminal running `macintile run` (SIGHUP) quits
        cleanly, as ctrl-c does: windows of hidden groups come back on
        screen. They stayed parked out of sight
      - a display that comes back (the lid opened, plugged in again)
        shows the group it showed; it showed its first group. Windows
        hidden in a shown group (stacked in a column) are hidden again
        out of sight when the displays change, or on a reload that finds
        other displays; they could show up where the old spot was. When
        macOS reports no displays for a moment, macintile keeps its
        screens; it failed and showed the first groups after
      - `lazy.restart()` comes back to the groups that were shown, with
        the same window focused; each screen went back to its first
        group, and often nothing had focus. (Quitting and starting again
        still starts from the first groups)
      - showing a group whose only windows float focuses one, also when
        none had focus since macintile started: it was taken for empty,
        and typing went nowhere
      - a window moved to a group in the Floating layout on another
        screen goes there; it stayed where it was. So do the windows of
        such a group when two screens trade groups
      - a config whose `keys`, `groups`, `layouts`, `float_rules`,
        `screens`, `widget_defaults`, or a group's `layout` or `matches`
        is of the wrong kind gets a message that says so, not a
        traceback; an error in the config names the file and line it
        came from, where Python knows them
      - Columns: closing or moving a window no longer leaves a small
        neighbour (or column) with a size below zero, which took several
        presses of a grow key to get out of

macintile 0.7.0, released 2026-12-17:
    * features
      - a bar can go at the bottom of a display: `Screen(bottom=...)`,
        alone or with `top`. It sits above the Dock, windows tile above
        it, and its menus and popups open upward
      - `Screen(wallpaper=..., wallpaper_mode=...)`, as in qtile: the
        display's desktop picture, set as the config loads and reloads
        (`"fill"`, `"fit"`, `"stretch"` or `"center"`)
      - `Wlan`, `Volume` and `Battery` take `icons` (lowest level first)
        and a `{icon}` field in `format`: the icon for the signal, volume
        or charge, 0..100% cut into as many equal slices as there are
        icons
    * bugfixes
      - AppMenu with a drawn popup style: a click on another title while
        a menu is open opens that title's menu; it only closed the open
        one
      - AppMenu shows nothing on an empty group: it kept the last app's
        menus, whose items acted on that app's windows, hidden in
        another group
      - with `click_desktop_on_empty_group`, a desktop click still
        waiting for the hidden windows to leave is dropped once focus
        moves on (a window, another screen); it could fire up to 300ms
        later and take focus back
      - AppMenu reads an app's menus with a shorter timeout, and leaves
        an app that answers slowly (hung) alone for 30 seconds: it
        stalled macintile for half a second every 5 seconds while a
        hung app was in front
      - after a restart, a floating window of a group not shown stays
        hidden; it came onto the current screen, over its group's
        windows, and its own group no longer brought it back
      - `macintile check` reports a group whose `layout` isn't in
        `layouts`, and a group that isn't a `Group`; it said OK, and
        macintile then failed to start
      - unplugging a display just after a click on its desktop, or while
        its empty group had focus, no longer breaks focus tracking until
        the next click
      - a floating window sent to a group shown on another display moves
        there; it stayed where it was, and its next move put it back in
        its old group
      - a `Match(func=...)` that raises counts as no match (logged once);
        it stopped the windows being looked at with it from ever being
        managed
      - a hung app's window keeps its last title for 5 seconds, not read
        again: WindowName (and anything else showing the title) stalled
        macintile half a second on every bar redraw

macintile 0.6.1, released 2026-12-15:
    * features
      - widget AppMenu: the front app's menus in the bar, as the macOS
        menu bar shows them: its name in bold, then File, Edit, View,
        ...; any app works. A click on a title opens that menu under it,
        in the widget's popup style, and the item picked is pressed in
        the app (`show_app_name`, `spacing`)
      - `click_desktop_on_empty_group` in the config (default False):
        switching to an empty group clicks its desktop, so Finder takes
        focus there and new windows open on that display (needs desktop
        items shown: Desktop & Dock > Show Items: On Desktop). Without
        it, macintile takes the keyboard (typing goes nowhere) and the
        last app stays in front, as on an empty macOS Space
      - a widget's piece can be bold (`Piece(..., bold=True)`), in the
        bold version of the widget's font
    * bugfixes
      - an empty group's desktop click was skipped when switching from
        a group with windows: macintile looked at the screen before the
        hidden windows had left it. It now looks again for up to 300ms
    * changes
      - modules moved to follow qtile's layout: one module per widget
        (widget/text.py split up), layout/xmonad.py (was monadtall.py),
        log_utils.py (was logs.py), a bar/ package (bar/config.py,
        bar/layout.py, bar/manager.py; was bar.py, barlayout.py,
        bars.py; `Bars` is `BarManager`) and a core/ package
        (core/manager.py, core/state.py; was wm.py, saved_groups.py).
        Configs are unaffected: `bar.Bar`, `widget.X`, `layout.X` and
        `lazy` are where they were

macintile 0.6.0, released 2026-12-15:
    * features
      - widget VPN: "VPN" in green while a VPN is connected, red when
        not (`text`, `disconnected_text`, `connected_foreground`,
        `disconnected_foreground`); it asks the system about the VPNs
        registered with it, and otherwise looks for a `utun` tunnel that
        is up, has an IPv4 address and has traffic routed through it, so
        a tunnel a client left behind on disconnecting shows as off;
        `service`, `interface` and `exclude` pick which VPN counts
      - popup styles: a widget's `popup` option sets how its popup menu
        looks; without one it stays the macOS menu. `TerminalStyle` (a
        box-drawn border, a block cursor, `[████░░]` sliders; colours,
        cursor, border style, check mark, slider characters, font),
        `FlatStyle` (a plain list, like dmenu or rofi) and `RetroStyle`
        (`theme="mac"` classic Mac OS, `theme="win95"` Windows 95) are
        drawn by macintile: they close on Escape, a click outside or a
        second click on the widget; the arrow keys move and adjust
        sliders, Return picks. `widget_defaults` can set one for every
        widget. The style also applies to the Apple menu (AppleLogo) and
        to another app's standard menu a widget's click opens
        (`lazy.open_menu_bar_item`); submenus open beside their line,
        and a popup taller than its display scrolls
      - bar decorations: a widget's `decorations` option draws `Pill` (a
        rounded box behind it; floating, with a transparent bar),
        `Powerline` (an arrow, slant or round separator from its
        background into its neighbour's), `Underline` and `Border`;
        `group=True` gives neighbouring widgets one shared decoration.
        A new decoration is a subclass filling in `draw` (and `room`)
      - a floating bar: `Bar(margin=..., radius=..., border=...,
        border_width=...)` keeps the bar off the display's edges, rounds
        it and outlines it; windows tile below it and its margin; beside
        a notch it is two pieces, one each side
    * bugfixes
      - an app's panel opened from a bar widget
        (`lazy.open_menu_bar_item`) stays under the widget while it is
        open; it jumped away when the app moved its menu bar item (the
        VPN client's, on connecting)
      - menus copied from other apps leave out Command alternates too
        (the Apple menu's Recent Items showed each item twice, with
        "Show … in Finder", which macOS shows only while Command is
        held)

macintile 0.5.0, released 2026-12-14:
    * features
      - Volume, Battery, Wlan and ControlCenter open macintile's own menu
        under the widget, in place of Control Center's panels, which
        macOS shows only from the active, visible menu bar (they
        flickered or took several clicks with the menu bar hidden and on
        a second display): Volume a volume slider, mute, the outputs to
        play through and Sound Settings; Battery the charge, the power
        source and the time left; Wlan Wi-Fi on/off, the network, its
        signal, IP address and router, and Wi-Fi Settings (to join
        another network); ControlCenter a menu of System Settings pages
      - `lazy.open_settings(page)` opens System Settings at a page:
        "wifi", "bluetooth", "sound", "displays", "focus", "battery",
        "control_center"
    * bugfixes
      - a window opened on one display and tiled on another fills its
        tile: the app could size it for the display it opened on,
        leaving a strip of the tile empty until a reload
      - a click on the focused window after a click on another screen's
        desktop makes its screen current again
      - a new window opens on an empty screen whose desktop was just
        clicked, not on the other screen
      - opening another app's menu bar panel from the bar no longer
        moves the pointer to the top edge

macintile 0.4.0, released 2026-12-13:
    * features
      - `Group(..., matches=[Match(...)])` sends an app's windows to that
        group, like qtile's: a new matching window opens there, hidden if
        the group isn't shown; macintile starting puts them back there too
      - `macintile service status` shows the running copy's version and
        start time, and says when the code on disk is newer (an upgrade,
        or an edit in a checkout) and a restart is needed
      - the screen indicator shows which display has focus: its group in
        `[ ]` (`ScreenIndicator(focused=..., focused_color=...)`), the
        other displays' in `( )`; `focused_color` colours the shown group
        with a single display too
      - windows keep their groups across a restart of macintile
        (`macintile service restart`, or quitting and starting it again):
        macintile quitting writes them to
        `~/.local/state/macintile/groups.json`, and the next one puts each
        window back, as long as its app kept running
      - a bar like qtile's (`screens = [Screen(top=bar.Bar([...]))]`)
        and `widget_defaults`; with the menu bar set to hide it takes the
        menu bar's place, over it, split around a MacBook's camera notch;
        `lazy.toggle_menu_bar()` hides the bars to reach the menu bar
      - widgets GroupBox, CurrentLayout, WindowName, Clock, Spacer, Sep,
        TextBox, GenPollText (your function's text, coloured with `Text`,
        run in a thread), AppleLogo (opens the Apple menu), and Wlan,
        Volume, Battery and ControlCenter, whose clicks open the system's
        Wi-Fi, sound and battery menus and Control Center
      - `lazy.open_menu_bar_item("SomeApp")` opens an app's menu bar
        menu, under the clicked widget when run from the bar, so apps
        that live in the menu bar stay in reach with it hidden
      - on a display with a bar, the screen indicator shows nothing
    * bugfixes

macintile 0.3.0, released 2026-12-12:
    * features
      - each display's menu bar shows only its own screen: all of its
        groups, the shown one in ( ), then that group's layout, e.g.
        `1 (2) 3 4 5 6  columns`; groups holding windows are black, empty
        ones white
      - the focused window has a border, from the layout's
        `border_width`, `border_focus` and (new) `border_radius`; qtile's
        defaults: 2px `#881111` for Columns, 1px `#0000ff` for floating
        windows; its corners follow each window's own rounding unless
        `border_radius` sets one
      - layout options are typed keyword arguments, so an editor or type
        checker reading the config completes them and catches typos and
        wrong types; `margin` is now an option of Columns only
      - a MonadTall layout, after qtile's: a main window beside a stack of
        the others; Columns' key commands work in it too
      - `screen_indicator = ScreenIndicator(...)` in the config sets how
        the menu bar indicator looks: the formats of the shown and other
        groups, the separator, whether empty groups and the layout show,
        and the colours; `screen_indicator = None` leaves it out of the
        menu bar
      - the default config has the MonadTall layout, and writes out the
        `ScreenIndicator` options
    * bugfixes
      - changing the layout on one screen no longer looks like it changed
        the other's too: the indicator named only the focused screen's
        layout, and macOS shows the same indicator on every display
      - windows with a minimum size (Chrome stops at 500x375) no longer
        overlap their neighbours when there is room: macintile learns the
        size and lays the others out around it; when there is not, they
        overlap evenly and stay on the display instead of hanging off it

macintile 0.2.0, released 2026-12-11:
    * features
      - reloading the config (mod+ctrl+r) applies all of it, as in
        qtile: groups and layouts too, not only keys and float rules;
        windows keep their group by name
    * bugfixes

macintile 0.1.6, released 2026-12-11:
    * features
    * bugfixes
      - a tiled window dragged or resized on its own screen snaps back to
        its tile when you let go; before, it stayed until the next layout
      - a click on a screen's empty desktop makes that screen current,
        so the next window opens there; before, only the key did
      - a window dragged onto another screen joins the group shown there
        (tiled ones are tiled there, floating ones stay where dropped);
        before, the next layout put it back on its old screen

macintile 0.1.5, released 2026-12-11:
    * features
    * bugfixes
      - the service's PATH leaves out every Python venv, not only
        macintile's own: a venv already on the PATH of the shell running
        `service enable` no longer follows into every terminal macintile
        opens; run `macintile service enable` again to apply

macintile 0.1.4, released 2026-12-11:
    * features
    * bugfixes
      - apps macintile starts (a terminal from a key) no longer get
        macintile's venv on their PATH; run `macintile service enable`
        again to apply

macintile 0.1.3, released 2026-12-11:
    * features
      - command line reworked (breaking):
        `macintile service enable | disable | restart | status` replace
        `install` / `uninstall` and add restart and status; `run` must be
        named (`macintile` alone shows help); `-v` is `--version`, debug
        logging is `run --verbose`; `--log-file` belongs to `run`
      - the default config is written on the first run without one;
        `init-config` is gone
      - shell tab completion (argcomplete)
      - imports are absolute only (ruff TID252)
      - licensed under MIT
      - native/ is type-checked: typings/ declares the pyobjc names it
        uses; pyright runs on the whole project in CI
      - CI tests on macOS 15 and 26, and checks every Apple name
        macintile uses exists there
    * bugfixes
      - after a crash, floating windows the crashed macintile had hidden
        come back on screen (tiled ones already did)

macintile 0.1.2, released 2026-12-11:
    * features
    * bugfixes
      - window commands (move to group, close, ...) did nothing on a
        Chrome window focused by clicking or cmd-tab: Accessibility does
        not report Chrome as the focused app, so ask NSWorkspace

macintile 0.1.1, released 2026-12-11:
    * features
      - `macintile run` logs to ~/.local/state/macintile/macintile.log
        (`$XDG_STATE_HOME`), rotated at 1 MB; `--log-file PATH` overrides it
      - `macintile install` / `uninstall`: start at login through
        ~/Applications/Macintile.app (a compiled launcher, so Accessibility
        is granted to "Macintile") and a LaunchAgent that restarts it
        after a crash
      - only one macintile runs at a time
      - on PyPI: CI on macOS, and a tag v<version> publishes a release
    * bugfixes
      - switching to an empty group now moves the active menu bar to its
        display (macintile clicks that display's desktop, then puts the
        cursor back), so its indicator is no longer dimmed

macintile 0.1.0, released 2026-12-11:
    * features
      - Columns layout (modelled on qtile's: focus, shuffle, grow, normalize,
        split/stack) and Floating
      - Groups, switched by parking hidden windows off-screen; groups pin to
        a display with `screen_affinity` (1-6 primary, 7-0 second by default)
      - Menu bar indicator of the groups and the current layout
        (`1 [2] 3  │  (7) 8   columns`) with Retile, Reload config and Quit
      - qtile-style Python config (`Key`, `Group`, `Match`, `lazy`) at
        ~/.config/macintile/config.py; `macintile init-config` writes the
        default one
      - Global hotkeys through a CGEventTap; bound keys don't reach the app
      - New windows tile, dialogs and fixed-size windows float, `float_rules`
        float others; quitting puts every hidden window back on screen
      - Default config: `alt+b` opens a new browser window (Chrome, else
        Firefox, else Safari), like `mod+b` in qtile
      - `macintile check` reports the Accessibility permission and the config
      - `--version` shows the commits since the last `v*` tag and the commit,
        also for an install from a git URL or `pip install .` (recorded in
        the wheel when it is built)
    * bugfixes
      - Apps that never announce their launch (a bare `alacritty` binary)
        are picked up when they come to the front, and by a 2s rescan
      - `Match(func=...)` in `float_rules` no longer floats every window
      - An app that quits while macintile is still attaching to it doesn't
        leave its pid ignored, so a new app reusing the pid is managed
      - A config that fails to load leaves no half-run module behind
      - Ctrl-C, SIGTERM and Quit stop macintile and restore hidden windows
      - Focusing a window on the other monitor (e.g. `alt+1` from group 7)
        works: windows are focused through SkyLight like yabai/AeroSpace, as
        macOS often ignores AX focus requests from a background process
      - Switching to an empty group on the other monitor takes keyboard
        focus off the old monitor's window (macintile itself becomes the
        front app, like clicking the empty desktop), so the next new window
        opens there; macOS re-activating the last app by itself (e.g. when
        the Alacritty.app wrapper quits) no longer pulls focus back, only a
        click, cmd-tab or a new window there does
