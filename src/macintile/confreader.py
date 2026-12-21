"""Loading the user's config file."""

from __future__ import annotations

import importlib
import importlib.util
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

from macintile import default_config, paths
from macintile import keys as keymod
from macintile.config import Group, Key, Match, Screen, ScreenIndicator
from macintile.errors import MacintileError
from macintile.layout import Columns, Layout


class ConfigError(MacintileError):
    pass


def write_default(path: Path) -> None:
    """Write the default config to ``path`` (the first time macintile runs
    without one), for the user to edit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(default_config.__file__, path)


@dataclass
class Config:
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
    spec = importlib.util.spec_from_file_location(
        "macintile_user_config", path
    )
    if spec is None or spec.loader is None:
        raise ConfigError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[spec.name]  # don't leave a half-run config behind
        raise
    return module


def load(path: str | Path | None = None) -> Config:
    """Load ``path``, else the default location, else the bundled
    default config."""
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
        raise ConfigError(f"error in config {p or '(default)'}: {e!r}") from e
    cfg = _config(module, p)
    validate(cfg)
    return cfg


def load_default(path: Path | None) -> Config:
    """The bundled default config, in place of the broken one at
    ``path``, which a reload reads again."""
    cfg = _config(_load_module(None), path)
    validate(cfg)
    return cfg


def _config(module: ModuleType, path: Path | None) -> Config:
    """What a config file's module sets, the rest filled in."""
    return Config(
        path=path,
        keys=list(getattr(module, "keys", [])),
        groups=list(
            getattr(module, "groups", None)
            or [Group(str(i)) for i in range(1, 10)]
        ),
        layouts=list(getattr(module, "layouts", None) or [Columns()]),
        float_rules=list(getattr(module, "float_rules", [])),
        screen_indicator=getattr(
            module, "screen_indicator", ScreenIndicator()
        ),
        screens=list(getattr(module, "screens", None) or []),
        widget_defaults=dict(getattr(module, "widget_defaults", None) or {}),
        click_desktop_on_empty_group=getattr(
            module, "click_desktop_on_empty_group", False
        ),
    )


def validate(cfg: Config) -> None:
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
        if g.layout is not None and g.layout.lower() not in layouts:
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
    keymap: dict[tuple[int, int], Key] = {}
    errors = []
    for key in keys:
        try:
            combo = keymod.parse(key.modifiers, key.key)
        except ValueError as e:
            errors.append(f"{key!r}: {e}")
            continue
        keymap[combo] = key  # later bindings win, like qtile
    if errors:
        raise ConfigError("bad keys: " + ", ".join(errors))
    return keymap
