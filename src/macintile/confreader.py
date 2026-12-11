"""Loading the user's config file."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from . import keys as keymod
from .config import Group, Key, Match
from .layout import Columns, Layout


class ConfigError(Exception):
    pass


@dataclass
class Config:
    path: Path | None
    keys: list[Key]
    groups: list[Group]
    layouts: list[Layout]
    float_rules: list[Match]


def default_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "macintile" / "config.py"


def _load_module(path: Path | None) -> ModuleType:
    if path is None:
        name = "macintile.default_config"
        if name in sys.modules:
            return importlib.reload(sys.modules[name])
        return importlib.import_module(name)
    directory = str(path.parent)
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
        p = default_path() if default_path().exists() else None
    try:
        module = _load_module(p)
    except ConfigError:
        raise
    except Exception as e:
        raise ConfigError(f"error in config {p or '(default)'}: {e!r}") from e

    cfg = Config(
        path=p,
        keys=list(getattr(module, "keys", [])),
        groups=list(
            getattr(module, "groups", None)
            or [Group(str(i)) for i in range(1, 10)]
        ),
        layouts=list(getattr(module, "layouts", None) or [Columns()]),
        float_rules=list(getattr(module, "float_rules", [])),
    )
    validate(cfg)
    return cfg


def validate(cfg: Config) -> None:
    problems = []
    names = [g.name for g in cfg.groups]
    if len(names) != len(set(names)):
        problems.append(f"duplicate group names: {names}")
    for layout in cfg.layouts:
        if not isinstance(layout, Layout):
            problems.append(f"not a layout: {layout!r}")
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
