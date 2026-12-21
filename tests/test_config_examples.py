"""The example configs in config_examples/ load and pass the checks."""

import sys
from pathlib import Path

import pytest

from macintile import confreader, default_config

ROOT = Path(__file__).parent.parent / "config_examples"
EXAMPLES = sorted(ROOT.glob("*/config.py"))


@pytest.fixture(autouse=True)
def _restore_sys_path():
    before = list(sys.path)
    yield
    sys.path[:] = before


def test_there_are_examples():
    names = {p.parent.name for p in EXAMPLES}
    assert {"no_macintile_bar", "simple", "pills"} <= names


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.parent.name)
def test_an_example_loads(path):
    cfg = confreader.load(path)
    assert cfg.keys and cfg.groups and cfg.layouts
    bar = path.parent.name != "no_macintile_bar"
    assert bool(cfg.screens) == bar
    assert (cfg.screen_indicator is None) == bar


def test_the_menu_bar_example_is_the_default_config():
    example = confreader.load(ROOT / "no_macintile_bar" / "config.py")
    default = confreader.load(default_config.__file__)
    assert [k.desc for k in example.keys] == [k.desc for k in default.keys]
    assert [g.name for g in example.groups] == [g.name for g in default.groups]
