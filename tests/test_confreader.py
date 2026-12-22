"""Mistakes in the config: each a ConfigError that says what is wrong."""

import pytest

from macintile import confreader
from macintile.confreader import ConfigError

IMPORTS = "from macintile.config import Group, Key, Match\n"


def error(tmp_path, text, name="config.py"):
    path = tmp_path / name
    path.write_text(text)
    with pytest.raises(ConfigError) as e:
        confreader.load(path)
    return str(e.value)


@pytest.mark.parametrize(
    "line, message",
    [
        ("keys = 5", "keys must be a list, not 5"),
        ("keys = None", "keys must be a list, not None"),
        ("groups = 5", "groups must be a list, not 5"),
        ("layouts = 5", "layouts must be a list, not 5"),
        ("float_rules = None", "float_rules must be a list, not None"),
        ("screens = 5", "screens must be a list, not 5"),
        ("widget_defaults = 5", "widget_defaults must be a dict, not 5"),
        ("keys = ['x']", "keys[0]: not a Key: 'x'"),
        ("keys = [Key([], 5)]", "keys[0]: the modifiers and the key must be"),
        ("keys = [Key([5], 'h')]", "keys[0]: the modifiers and the key"),
        ("groups = [Group('a', layout=5)]", "group 'a': layout must be"),
        (
            "groups = [Group('a', matches=Match(app='x'))]",
            "group 'a': matches must be a list of Match(...)",
        ),
    ],
)
def test_a_value_of_the_wrong_kind_says_so(tmp_path, line, message):
    assert message in error(tmp_path, IMPORTS + line)


def test_an_error_names_its_line(tmp_path):
    text = (
        "from macintile import widget\n"
        "\n"
        "clock = widget.Clock(update_interval='1')\n"
    )
    assert error(tmp_path, text) == (
        f"{tmp_path}/config.py, line 3: Clock: update_interval must be a "
        "number of at least 0, not '1'"
    )


def test_other_errors_name_their_line_and_type(tmp_path):
    assert error(tmp_path, "x = 1\nx.y\n") == (
        f"{tmp_path}/config.py, line 2: AttributeError: "
        "'int' object has no attribute 'y'"
    )
    message = error(tmp_path, "x = 1\ngroups = [\n")
    assert message.startswith(f"{tmp_path}/config.py, line 2: SyntaxError: ")


def test_an_error_in_a_helper_names_the_helper(tmp_path):
    (tmp_path / "helper_with_error.py").write_text("\n\n1 / 0\n")
    assert error(tmp_path, "import helper_with_error\n") == (
        f"{tmp_path}/helper_with_error.py, line 3: "
        "ZeroDivisionError: division by zero"
    )


def test_a_linked_config_names_its_line(tmp_path):
    real = tmp_path / "dotfiles"
    real.mkdir()
    (real / "config.py").write_text("1 / 0\n")
    (tmp_path / "link").symlink_to(real)
    with pytest.raises(ConfigError, match=r"config\.py, line 1: ZeroDiv"):
        confreader.load(tmp_path / "link" / "config.py")


def test_a_mistake_nobody_thought_of_is_still_a_config_error(
    tmp_path, monkeypatch
):
    def validate(cfg):
        raise AttributeError("surprise")

    monkeypatch.setattr(confreader, "validate", validate)
    assert "surprise" in error(tmp_path, "")


def test_empty_settings_are_filled_in(tmp_path):
    path = tmp_path / "config.py"
    path.write_text("groups = []\nlayouts = None\nscreens = None\n")
    cfg = confreader.load(path)
    assert len(cfg.groups) == 9 and len(cfg.layouts) == 1
    assert cfg.screens == [] and cfg.keys == []


def test_a_reload_reads_a_folder_without_an_init_again(tmp_path):
    import sys

    themes = tmp_path / "themes_no_init"
    themes.mkdir()
    (themes / "one.py").write_text("NAMES = ['a']\n")
    config = tmp_path / "config.py"
    config.write_text(
        IMPORTS + "from themes_no_init import one as theme\n"
        "groups = [Group(n) for n in theme.NAMES]\n"
    )
    try:
        assert [g.name for g in confreader.load(config).groups] == ["a"]
        # its size changes too: an edit within the same second, read again
        (themes / "one.py").write_text("NAMES = ['b', 'c']\n")
        assert [g.name for g in confreader.load(config).groups] == ["b", "c"]
    finally:
        for name in ("themes_no_init", "themes_no_init.one"):
            sys.modules.pop(name, None)
        sys.path.remove(str(tmp_path))


def test_a_reload_reads_the_configs_helpers_again(tmp_path):
    import sys

    helpers = tmp_path / "helpers"
    helpers.mkdir()
    (helpers / "__init__.py").write_text("")
    (helpers / "names.py").write_text("NAMES = ['a']\n")
    (tmp_path / "groups_of.py").write_text("from helpers.names import NAMES\n")
    config = tmp_path / "config.py"
    config.write_text(
        IMPORTS + "from groups_of import NAMES\n"
        "groups = [Group(n) for n in NAMES]\n"
    )
    try:
        assert [g.name for g in confreader.load(config).groups] == ["a"]
        # its size changes too: an edit within the same second, read again
        (helpers / "names.py").write_text("NAMES = ['b', 'c']\n")
        assert [g.name for g in confreader.load(config).groups] == ["b", "c"]
        assert "pytest" in sys.modules  # others stay
    finally:
        for name in ("groups_of", "helpers", "helpers.names"):
            sys.modules.pop(name, None)
        sys.path.remove(str(tmp_path))
