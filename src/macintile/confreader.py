"""Loading the user's config file."""

from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import shutil
import sys
import traceback
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

from macintile import default_config, paths
from macintile import keys as keymod
from macintile.config import Group, Key, Match, Screen, ScreenIndicator
from macintile.errors import MacintileError
from macintile.layout import Columns, Layout

log = logging.getLogger(__name__)


class ConfigError(MacintileError):
    """The config can't be loaded, or is wrong."""

    pass


def write_default(path: Path) -> None:
    """Write the default config to `path`, for the user to edit.

    Done the first time macintile runs without one.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(default_config.__file__, path)


@dataclass
class Config:
    """A loaded config: what macintile uses of the config file."""

    path: Path | None
    keys: list[Key]
    groups: list[Group]
    layouts: list[Layout]
    float_rules: list[Match]
    screen_indicator: ScreenIndicator | None
    screens: list[Screen] = field(default_factory=list)
    widget_defaults: dict[str, Any] = field(default_factory=dict)
    # an empty group's focus clicks its desktop (Finder takes focus there);
    # False: macintile takes the keyboard, the last app stays in front
    click_desktop_on_empty_group: bool = False


def _load_module(path: Path | None) -> ModuleType:
    """Run the config file as a module (None: the default config)."""
    if path is None:
        paths.set_config_dir(None)
        name = "macintile.default_config"
        if name in sys.modules:
            return importlib.reload(sys.modules[name])
        return importlib.import_module(name)
    directory = str(path.parent)
    paths.set_config_dir(path.parent)  # relative pictures: from here
    if directory not in sys.path:
        sys.path.insert(0, directory)  # let the config import its own helpers
    _forget_helpers()
    spec = importlib.util.spec_from_file_location(
        "macintile_user_config", path
    )
    if spec is None or spec.loader is None:
        raise ConfigError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    before = set(sys.modules)
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[spec.name]  # don't leave a half-run config behind
        raise
    finally:
        _note_helpers(before, path.parent)
    return module


# modules the last config imported from its folder: its own helpers
_helpers: set[str] = set()


def _forget_helpers() -> None:
    """Forget the helpers the last config imported.

    So that a reload reads them again, as qtile does.
    """
    importlib.invalidate_caches()  # a helper made since
    for name in _helpers:
        sys.modules.pop(name, None)
    _helpers.clear()


def _note_helpers(before: set[str], directory: Path) -> None:
    """Note the modules imported since `before` from the config's folder.

    Not packages installed in it (a venv), nor any imported already.
    """
    folder = directory.resolve()
    for name in set(sys.modules) - before:
        module = sys.modules.get(name)
        file = getattr(module, "__file__", None)
        if not file:  # a folder without an __init__.py has only a path
            file = next(iter(getattr(module, "__path__", ())), None)
        if not file or "site-packages" in Path(file).parts:
            continue
        try:
            if Path(file).resolve().is_relative_to(folder):
                _helpers.add(name)
        except OSError:
            pass


def load(path: str | Path | None = None) -> Config:
    """Load the config.

    Args:
        path: The config file. None: the default location, else the bundled
            default config.
    """
    if path is not None:
        p: Path | None = Path(path).expanduser()
        if not p.exists():
            raise ConfigError(f"config file not found: {p}")
    else:
        p = paths.config_file() if paths.config_file().exists() else None
    try:
        module = _load_module(p)
    except ConfigError:
        raise
    except Exception as e:
        raise ConfigError(_where_and_what(e, p)) from e
    try:
        cfg = _config(module, p)
        validate(cfg)
    except ConfigError:
        raise
    except Exception as e:  # a mistake validate() doesn't know
        log.info("checking the config failed", exc_info=True)
        raise ConfigError(f"error in config {p or '(default)'}: {e!r}") from e
    return cfg


def _where_and_what(e: Exception, path: Path | None) -> str:
    """An error raised while the config ran, for the user.

    The file and line it came from, if in the config's folder (the config, a
    helper module), and what is wrong.
    """
    # macintile's own checks raise ValueError, with a message that says it
    what = str(e) if type(e) is ValueError else f"{type(e).__name__}: {e}"
    if path is None:
        return f"error in config (default): {what}"
    if isinstance(e, SyntaxError) and e.filename and e.lineno:
        return f"{e.filename}, line {e.lineno}: {type(e).__name__}: {e.msg}"
    # as given, and with links followed: a config may be a link
    folders = {path.absolute().parent, path.resolve().parent}
    for frame in reversed(traceback.extract_tb(e.__traceback__)):
        if any(Path(frame.filename).is_relative_to(f) for f in folders):
            return f"{frame.filename}, line {frame.lineno}: {what}"
    return f"error in config {path}: {what}"


def load_default(path: Path | None) -> Config:
    """The bundled default config, in place of a broken one.

    Args:
        path: The broken one, read again on a reload.
    """
    cfg = _config(_load_module(None), path)
    validate(cfg)
    return cfg


def _config(module: ModuleType, path: Path | None) -> Config:
    """What a config file's module sets, the rest filled in."""

    def setting(name: str, default: Any = None) -> Any:
        return getattr(module, name, default)

    def items(name: str, value: Any) -> list[Any]:
        if not isinstance(value, Iterable):
            raise ConfigError(f"{name} must be a list, not {value!r}")
        return list(value)

    defaults = setting("widget_defaults") or {}
    try:
        widget_defaults = dict(defaults)
    except (TypeError, ValueError):
        raise ConfigError(
            f"widget_defaults must be a dict, not {defaults!r}"
        ) from None
    return Config(
        path=path,
        keys=items("keys", setting("keys", [])),
        groups=items(
            "groups",
            setting("groups") or [Group(str(i)) for i in range(1, 10)],
        ),
        layouts=items("layouts", setting("layouts") or [Columns()]),
        float_rules=items("float_rules", setting("float_rules", [])),
        screen_indicator=setting("screen_indicator", ScreenIndicator()),
        screens=items("screens", setting("screens") or []),
        widget_defaults=widget_defaults,
        click_desktop_on_empty_group=setting(
            "click_desktop_on_empty_group", False
        ),
    )


def validate(cfg: Config) -> None:
    """Check the config's objects.

    Raises:
        ConfigError: Listing every problem found.
    """
    problems = []
    for g in cfg.groups:
        if not isinstance(g, Group):
            problems.append(f"not a Group: {g!r}")
    groups = [g for g in cfg.groups if isinstance(g, Group)]
    names = [g.name for g in groups]
    if len(names) != len(set(names)):
        problems.append(f"duplicate group names: {names}")
    for layout in cfg.layouts:
        if not isinstance(layout, Layout):
            problems.append(f"not a layout: {layout!r}")
    layouts = [lay.name for lay in cfg.layouts if isinstance(lay, Layout)]
    for g in groups:
        if not isinstance(g.matches, Iterable):
            problems.append(
                f"group {g.name!r}: matches must be a list of Match(...), "
                f"not {g.matches!r}"
            )
        else:
            for m in g.matches:
                if not isinstance(m, Match):
                    problems.append(f"group {g.name!r}: not a Match: {m!r}")
        aff = g.screen_affinity
        if aff is not None and (
            not isinstance(aff, int) or isinstance(aff, bool)
        ):
            problems.append(
                f"group {g.name!r}: screen_affinity must be a whole number "
                f"or None, not {aff!r}"
            )
        if g.layout is not None and not isinstance(g.layout, str):
            problems.append(
                f"group {g.name!r}: layout must be a layout's name, "
                f"not {g.layout!r}"
            )
        elif g.layout is not None and g.layout.lower() not in layouts:
            problems.append(
                f"group {g.name!r}: no layout named {g.layout!r}"
                f" in layouts ({', '.join(layouts)})"
            )
    for i, m in enumerate(cfg.float_rules):
        if not isinstance(m, Match):
            problems.append(f"float_rules[{i}]: not a Match: {m!r}")
    ind = cfg.screen_indicator
    if ind is not None and not isinstance(ind, ScreenIndicator):
        problems.append(f"screen_indicator: not a ScreenIndicator: {ind!r}")
    if not isinstance(cfg.click_desktop_on_empty_group, bool):
        problems.append(
            "click_desktop_on_empty_group: True or False, not "
            f"{cfg.click_desktop_on_empty_group!r}"
        )
    for i, screen in enumerate(cfg.screens):
        if not isinstance(screen, Screen):
            problems.append(f"screens[{i}]: not a Screen: {screen!r}")
        else:
            pic = screen.wallpaper
            if pic is not None and not os.path.isfile(pic):
                problems.append(f"screens[{i}]: no wallpaper at {pic}")
            for bar in screen.bars.values():
                try:
                    bar.configure(cfg.widget_defaults)
                except ValueError as e:
                    problems.append(f"screens[{i}]: {e}")
    try:
        build_keymap(cfg.keys)
    except ConfigError as e:
        problems.append(str(e))
    if problems:
        raise ConfigError("; ".join(problems))


def build_keymap(keys: list[Key]) -> dict[tuple[int, int], Key]:
    """The config's keys, by (keycode, modifier mask); later bindings win.

    Raises:
        ConfigError: A key or modifier name is unknown, or not a string.
    """
    keymap: dict[tuple[int, int], Key] = {}
    errors = []
    for i, key in enumerate(keys):
        if not isinstance(key, Key):
            errors.append(f"keys[{i}]: not a Key: {key!r}")
            continue
        if not all(isinstance(k, str) for k in (key.key, *key.modifiers)):
            errors.append(
                f"keys[{i}]: the modifiers and the key must be strings, "
                f"not {key.modifiers!r} and {key.key!r}"
            )
            continue
        try:
            combo = keymod.parse(key.modifiers, key.key)
        except ValueError as e:
            errors.append(f"{key!r}: {e}")
            continue
        keymap[combo] = key  # later bindings win, like qtile
    if errors:
        raise ConfigError("bad keys: " + ", ".join(errors))
    return keymap
