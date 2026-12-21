import filecmp
import os
import sys

import pytest

from macintile import default_config, instance, paths, permission, version
from macintile.cli.commands import check, run, service
from macintile.cli.parser import build_parser
from macintile.confreader import write_default
from macintile.errors import MacintileError
from macintile.geometry import Rect, stranded


def parse(*argv):
    return build_parser().parse_args(list(argv))


def test_a_command_is_required(capsys):
    with pytest.raises(SystemExit) as e:
        parse()
    assert e.value.code == 2


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        parse("-v")
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == f"macintile {version()}"


def test_run_options():
    args = parse("--config", "~/x.py", "run", "--verbose", "--log-file", "l")
    assert args.func is run.run
    assert (args.config, args.verbose, args.log_file) == ("~/x.py", True, "l")


def test_check():
    assert parse("check").func is check.run


def test_check_without_the_terminals_permission(tmp_path, monkeypatch, capsys):
    from macintile.native import autostart

    config = tmp_path / "config.py"
    write_default(config)
    args = parse("--config", str(config), "check")
    monkeypatch.setattr(permission, "granted", lambda: False)
    monkeypatch.setattr(autostart, "is_enabled", lambda: True)
    # a terminal opened by an older macintile still has the mark
    monkeypatch.setenv(autostart.AT_LOGIN_ENV, "1")
    monkeypatch.setenv("TERM_PROGRAM", "ghostty")

    monkeypatch.setattr(instance, "is_running", lambda: True)
    check.run(args)
    assert "not granted to ghostty" in capsys.readouterr().out

    monkeypatch.setattr(instance, "is_running", lambda: False)
    with pytest.raises(MacintileError, match="check failed"):
        check.run(args)
    assert "Grant it to: ghostty" in capsys.readouterr().err


def test_the_login_mark_is_kept_from_programs_but_not_from_a_restart(
    monkeypatch,
):
    from macintile.native.autostart import AT_LOGIN_ENV

    monkeypatch.setattr(permission, "_at_login", False)
    monkeypatch.setenv(AT_LOGIN_ENV, "1")
    permission.take_login_mark()
    assert permission.at_login()
    assert AT_LOGIN_ENV not in os.environ
    assert permission.restart_env()[AT_LOGIN_ENV] == "1"

    permission.take_login_mark()  # started from a terminal: no mark
    assert not permission.at_login()
    assert AT_LOGIN_ENV not in permission.restart_env()


def _run(tmp_path, monkeypatch, config, start=lambda wm: None):
    """``macintile run`` with ``config``, without the OS: the config it
    started with, and the notifications."""
    from macintile.core import manager
    from macintile.native import notify

    path = tmp_path / "config.py"
    if config is not None:
        path.write_text(config)
    started, notified = [], []

    class WM:
        def __init__(self, config):
            started.append(config)

        def run(self):
            start(self)

    monkeypatch.setattr(run.log_utils, "setup", lambda *args: None)
    monkeypatch.setattr(instance, "acquire", lambda version: True)
    monkeypatch.setattr(permission, "_at_login", False)
    monkeypatch.setattr(permission, "granted", lambda: True)
    monkeypatch.setattr(manager, "WindowManager", WM)
    monkeypatch.setattr(notify, "notify", lambda *a: notified.append(a))
    try:
        run.run(parse("--config", str(path), "run"))
    finally:
        paths.set_config_dir(None)
    return path, started, notified


@pytest.mark.parametrize("config", ["groups = [", "keys = 5"])
def test_a_broken_config_starts_the_default_one(
    tmp_path, monkeypatch, caplog, config
):
    path, started, notified = _run(tmp_path, monkeypatch, config)
    assert len(started) == 1 and started[0].keys  # the default's
    assert started[0].path == path  # what a reload reads
    assert [title for title, _ in notified] == [
        "Broken config: using the default"
    ]
    assert "broken config" in caplog.text


def test_a_good_config_starts_without_a_notification(tmp_path, monkeypatch):
    _, started, notified = _run(tmp_path, monkeypatch, "keys = []")
    assert started[0].keys == [] and not notified


def test_a_given_config_that_does_not_exist_is_an_error(tmp_path, monkeypatch):
    with pytest.raises(MacintileError, match="not found"):
        _run(tmp_path, monkeypatch, None)


def test_a_crash_is_logged(tmp_path, monkeypatch, caplog):
    def crash(wm):
        raise RuntimeError("boom")

    with pytest.raises(SystemExit) as e:
        _run(tmp_path, monkeypatch, "", crash)
    assert e.value.code == 1
    assert "boom" in caplog.text


def test_the_service_writes_to_the_one_log():
    from macintile.native import autostart

    plist = autostart._agent_plist()
    log = str(paths.log_file())
    assert plist["StandardOutPath"] == plist["StandardErrorPath"] == log


@pytest.mark.parametrize("command", ["enable", "disable", "restart", "status"])
def test_service_commands(command):
    args = parse("service", command)
    assert args.func is service.run and args.service_command == command


def test_service_needs_a_subcommand():
    with pytest.raises(SystemExit) as e:
        parse("service")
    assert e.value.code == 2


def test_service_runs_this_python(tmp_path):
    config = tmp_path / "config.py"
    assert service._command(None) == [sys.executable, "-m", "macintile", "run"]
    assert service._command(str(config)) == [
        sys.executable,
        "-m",
        "macintile",
        "--config",
        str(config),
        "run",
    ]


def test_write_default(tmp_path):
    path = tmp_path / "macintile" / "config.py"
    write_default(path)
    assert filecmp.cmp(path, default_config.__file__, shallow=False)


def test_stranded():
    laptop = Rect(0, 0, 1728, 1117)
    above = Rect(-92, -1080, 1920, 1080)
    screens = [laptop, above]
    assert not stranded(Rect(100, 100, 800, 600), screens)
    assert not stranded(Rect(0, -900, 800, 600), screens)
    # parked in the laptop's bottom-right corner, a 1px sliver showing
    assert stranded(Rect(1727, 1116, 800, 600), screens)


LAUNCHCTL_PRINT = """gui/501/local.macintile = {
	active count = 1
	state = running
	program = /Users/me/Applications/Macintile.app/Contents/MacOS/Macintile
	pid = 4321
	last exit code = 1
}
"""


def test_launchctl_print_fields():
    from macintile.native import autostart

    assert autostart._pid(LAUNCHCTL_PRINT) == 4321
    assert autostart._field(LAUNCHCTL_PRINT, "last exit code") == "1"
    assert autostart._field(LAUNCHCTL_PRINT, "nothing") is None


def test_service_path_drops_venvs_and_repeats(tmp_path):
    from macintile.native.autostart import service_path

    venvs = [tmp_path / "home" / ".venv", tmp_path / "repo" / ".venv"]
    for venv in venvs:
        (venv / "bin").mkdir(parents=True)
        (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    conda = tmp_path / "miniforge3" / "bin"  # not a venv: kept
    conda.mkdir(parents=True)
    path = ":".join(
        [str(venvs[0] / "bin"), "/usr/bin", str(conda), str(venvs[1] / "bin")]
    )
    assert service_path(path) == f"/usr/bin:{conda}"
    assert service_path("/a::/b:/a") == "/a:/b"


def test_lock_says_who_runs(tmp_path, monkeypatch):
    import os
    import time

    from macintile import instance, paths

    monkeypatch.setattr(paths, "lock_file", lambda: tmp_path / "lock")
    monkeypatch.setattr(instance, "_held", None)
    assert instance.running() is None

    before = time.time()
    assert instance.acquire("0.4.0")
    try:
        r = instance.running()
        assert r is not None
        assert (r.pid, r.version) == (os.getpid(), "0.4.0")
        assert before <= r.started <= time.time()
        # the files on disk are older than a copy started now...
        assert not instance.code_changed_after(time.time() + 1)
        # ...and newer than one started long ago
        assert instance.code_changed_after(0)
    finally:
        assert instance._held is not None
        os.close(instance._held)


def test_lock_from_an_older_macintile(tmp_path, monkeypatch):
    import fcntl
    import os

    from macintile import instance, paths

    lock = tmp_path / "lock"
    monkeypatch.setattr(paths, "lock_file", lambda: lock)
    fd = os.open(lock, os.O_RDWR | os.O_CREAT)
    fcntl.flock(fd, fcntl.LOCK_EX)  # held, but nothing written in it
    try:
        assert instance.is_running()
        assert instance.running() is None
    finally:
        os.close(fd)
