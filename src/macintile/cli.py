"""Command line: ``macintile [run|check|init-config|install|uninstall]``."""

from __future__ import annotations

import argparse
import fcntl
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import logs, paths, version

ACCESSIBILITY_PANE = (
    "x-apple.systempreferences:com.apple.preference.security"
    "?Privacy_Accessibility"
)


_lock_fd: int | None = None  # held for the life of `run`


def _permission_holder() -> str:
    """Who macOS checks the Accessibility permission against."""
    from .native.autostart import AT_LOGIN_ENV

    if os.environ.get(AT_LOGIN_ENV):
        return '"Macintile" (started at login)'
    host = os.environ.get("TERM_PROGRAM") or "the app that launched macintile"
    if host == "tmux":
        return "the terminal app running tmux (e.g. Alacritty, Ghostty)"
    return host


def _check_permission(prompt: bool) -> bool:
    """Whether Accessibility is granted; if not, say to whom to grant it,
    and with ``prompt`` open the settings for it."""
    from .native import ax

    if ax.is_trusted():
        return True
    print(
        "macintile needs Accessibility access.\n"
        f"  Grant it to: {_permission_holder()}\n"
        "  System Settings → Privacy & Security → Accessibility",
        file=sys.stderr,
    )
    if prompt:
        ax.is_trusted(prompt=True)
        subprocess.run(["open", ACCESSIBILITY_PANE], check=False)
    return False


def _should_prompt() -> bool:
    """Open the Accessibility settings: always from a terminal, but at
    login only on the first try, not on every launchd retry."""
    from .native.autostart import AT_LOGIN_ENV

    if not os.environ.get(AT_LOGIN_ENV):
        return True
    marker = paths.permission_asked_file()
    if marker.exists():
        return False
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()
    return True


def _take_lock() -> int | None:
    """The run lock's fd, or None if another macintile holds it."""
    path = paths.lock_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def _single_instance() -> bool:
    """Take the run lock for this process; False if another holds it."""
    global _lock_fd
    _lock_fd = _take_lock()
    return _lock_fd is not None


def _is_running() -> bool:
    fd = _take_lock()
    if fd is None:
        return True
    os.close(fd)  # releases it
    return False


def cmd_run(args: argparse.Namespace) -> int:
    from .confreader import ConfigError, load

    if not _single_instance():
        # exit 0: the LaunchAgent must not keep retrying
        print("macintile is already running", file=sys.stderr)
        return 0
    if not _check_permission(prompt=_should_prompt()):
        # A process never sees a grant made after it asked (macOS caches
        # the answer), so exit: launchd starts a new one 10 s later.
        return 1
    try:
        config = load(args.config)
    except ConfigError as e:
        print(f"macintile: {e}", file=sys.stderr)
        return 1
    log = logging.getLogger(__name__)
    log.info("macintile %s", version())
    log.info("config: %s", config.path or "(built-in default)")
    log.info("log file: %s", args.log_path)

    from .wm import WindowManager

    WindowManager(config).run()
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    from .confreader import ConfigError, load

    ok = _check_permission(prompt=False)
    if ok:
        print("Accessibility: granted")
    try:
        cfg = load(args.config)
        print(
            f"Config: OK ({cfg.path or 'built-in default'}), "
            f"{len(cfg.keys)} keys, {len(cfg.groups)} groups, "
            f"layouts: {[layout.name for layout in cfg.layouts]}"
        )
    except ConfigError as e:
        print(f"Config: ERROR {e}")
        ok = False
    if not args.config and not paths.config_file().exists():
        print(
            f"(no user config at {paths.config_file()}; "
            "run `macintile init-config`)"
        )
    from .native import autostart

    print(f"Log file: {args.log_path}")
    at_login = "installed" if autostart.is_installed() else "not installed"
    print(f"Start at login: {at_login}")
    return 0 if ok else 1


def cmd_init_config(args: argparse.Namespace) -> int:
    from . import default_config

    dest = (
        Path(args.config).expanduser() if args.config else paths.config_file()
    )
    if dest.exists() and not args.force:
        print(
            f"{dest} already exists (use --force to overwrite)",
            file=sys.stderr,
        )
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(default_config.__file__, dest)
    print(f"wrote {dest}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    from .native import autostart

    command = [sys.executable, "-m", "macintile"]
    if args.config:
        command += ["-c", str(Path(args.config).expanduser().resolve())]
    command.append("run")
    # A macintile holding the lock that launchd didn't start: from a terminal.
    from_terminal = _is_running() and not autostart.is_loaded()
    try:
        built = autostart.install(command, start=not args.no_start)
    except autostart.InstallError as e:
        print(f"macintile: {e}", file=sys.stderr)
        return 1
    print(f"Installed {autostart.APP}")
    print(f"  starts at login through {autostart.AGENT}")
    print(f"  runs: {' '.join(command)}")
    print(f"  logs to: {paths.log_file()}")
    if built:
        print(
            '\nGrant Accessibility to "Macintile" when macOS asks (System '
            "Settings → Privacy & Security → Accessibility); macintile "
            "starts as soon as it is granted."
        )
    if from_terminal and not args.no_start:
        print(
            "\nA macintile is already running, so the installed one waits: "
            "quit this one and it starts at the next login, or now with\n"
            f"  launchctl kickstart gui/{os.getuid()}/{autostart.LABEL}"
        )
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    from .native import autostart

    autostart.uninstall()
    print(f"Removed {autostart.APP} and {autostart.AGENT}")
    print('You can remove "Macintile" from Accessibility in System Settings.')
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="macintile", description=__doc__)
    parser.add_argument(
        "-c",
        "--config",
        help="config file (default: ~/.config/macintile/config.py)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="debug logging"
    )
    parser.add_argument(
        "--log-file",
        help=f"log file for run (default: {paths.log_file()})",
    )
    parser.add_argument("--version", action="version", version=version())
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="run the window manager (default)")
    sub.add_parser("check", help="check permissions and config")
    p = sub.add_parser("init-config", help="write the default config to edit")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("install", help="start macintile at login")
    p.add_argument(
        "--no-start", action="store_true", help="don't start it now"
    )
    sub.add_parser("uninstall", help="stop starting macintile at login")
    args = parser.parse_args(argv)

    args.log_path = (
        Path(args.log_file).expanduser() if args.log_file else paths.log_file()
    )
    running = args.command in (None, "run")
    logs.setup(args.verbose, args.log_path if running else None)
    handlers = {
        "run": cmd_run,
        None: cmd_run,
        "check": cmd_check,
        "init-config": cmd_init_config,
        "install": cmd_install,
        "uninstall": cmd_uninstall,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
