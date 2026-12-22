"""The example configs in config_examples/ load and pass the checks."""

import sys
from pathlib import Path

import pytest

from macintile import confreader, default_config, widget

ROOT = Path(__file__).parent.parent / "config_examples"
EXAMPLES = sorted(ROOT.glob("*/config.py"))
REST = "# -- the rest: the same in every example "


@pytest.fixture(autouse=True)
def _restore_sys_path():
    before = list(sys.path)
    yield
    sys.path[:] = before


def test_there_are_examples():
    names = {p.parent.name for p in EXAMPLES}
    assert names == {
        "macos",
        "floating",
        "pills",
        "powerline",
        "menus_and_icons",
    }


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.parent.name)
def test_an_example_loads(path):
    cfg = confreader.load(path)
    assert cfg.keys and cfg.groups and cfg.layouts
    assert cfg.screens
    assert cfg.screen_indicator is None


def test_the_menus_example_has_its_picture():
    path = ROOT / "menus_and_icons" / "config.py"
    menu = confreader.load(path).screens[0].bars["top"].widgets[0]
    assert isinstance(menu, widget.Menu)
    picture = menu.text
    assert isinstance(picture, widget.Picture)
    assert Path(picture.path) == path.parent / "apple.png"
    assert Path(picture.path).is_file()


def _rest(path):
    """An example's part after the bar's."""
    _, found, rest = path.read_text().partition(REST)
    assert found, f"{path}: no {REST!r} line"
    return rest


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.parent.name)
def test_only_the_bar_differs(path):
    assert _rest(path) == _rest(EXAMPLES[0])


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.parent.name)
def test_the_rest_is_as_in_the_default_config(path):
    example = confreader.load(path)
    default = confreader.load(default_config.__file__)
    # the examples add one key: hiding the bar to reach the menu bar
    keys = [
        repr(k)
        for k in example.keys
        if k.key != "b" or "control" not in k.modifiers
    ]
    assert keys == [repr(k) for k in default.keys]
    assert [g.name for g in example.groups] == [g.name for g in default.groups]
