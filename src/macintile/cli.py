"""Command line: ``macintile [run|check|init-config]``."""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import logs, version

ACCESSIBILITY_PANE = (
    "x-apple.systempreferences:com.apple.preference.security"
    "?Privacy_Accessibility"
)


def _check_permission(prompt: bool) -> bool:
    from .native import ax

    if ax.is_trusted():
        return True
    host = os.environ.get("TERM_PROGRAM") or "the app that launched macintile"
    if host == "tmux":
        host = "the terminal app running tmux (e.g. Alacritty, Ghostty, iTerm)"
    print(
        "macintile needs Accessibility access.\n"
        f"  Grant it to: {host}  (or, when run by launchd, to "
        f"{os.path.realpath(sys.executable)})\n"
        "  System Settings → Privacy & Security → Accessibility\n"
        "  Then restart that app and run macintile again.",
        file=sys.stderr,
    )
    if prompt:
        ax.is_trusted(prompt=True)
        subprocess.run(["open", ACCESSIBILITY_PANE], check=False)
    return False


def cmd_run(args: argparse.Namespace) -> int:
    from .confreader import ConfigError, load

    if not _check_permission(prompt=True):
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
    from .confreader import ConfigError, default_path, load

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
    if not args.config and not default_path().exists():
        print(
            f"(no user config at {default_path()}; "
            "run `macintile init-config`)"
        )
    print(f"Log file: {args.log_path}")
    return 0 if ok else 1


def cmd_init_config(args: argparse.Namespace) -> int:
    from . import default_config
    from .confreader import default_path

    dest = Path(args.config).expanduser() if args.config else default_path()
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
        help=f"log file for run (default: {logs.default_path()})",
    )
    parser.add_argument("--version", action="version", version=version())
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="run the window manager (default)")
    sub.add_parser("check", help="check permissions and config")
    p = sub.add_parser("init-config", help="write the default config to edit")
    p.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    args.log_path = (
        Path(args.log_file).expanduser()
        if args.log_file
        else logs.default_path()
    )
    running = args.command in (None, "run")
    logs.setup(args.verbose, args.log_path if running else None)
    handlers = {
        "run": cmd_run,
        None: cmd_run,
        "check": cmd_check,
        "init-config": cmd_init_config,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
