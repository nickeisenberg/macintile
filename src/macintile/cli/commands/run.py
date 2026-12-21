from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from macintile import instance, log_utils, paths, permission, version
from macintile.errors import MacintileError

log = logging.getLogger(__name__)


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "run",
        help="Run the window manager in this terminal.",
        description=(
            "Run the window manager until ctrl-c, the quit key or Quit in "
            "the menu bar; quitting puts every hidden window back on "
            "screen. Without a config file, writes the default one to "
            f"{paths.config_file()} first, to edit. Logs to the terminal "
            "and to a log file."
        ),
    )
    parser.add_argument(
        "--verbose", action="store_true", help="Log debug messages too."
    )
    parser.add_argument(
        "--log-file",
        metavar="PATH",
        help=f"Log file (default: {paths.log_file()}).",
    )
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> None:
    from macintile.confreader import load, write_default

    permission.take_login_mark()

    log_file = (
        Path(args.log_file).expanduser() if args.log_file else paths.log_file()
    )

    log_utils.setup(args.verbose, log_file)

    if not instance.acquire(version()):
        # not an error: the login service must not keep retrying
        print("macintile is already running", file=sys.stderr)
        return

    if not permission.granted():
        permission.explain()

        permission.ask()

        # A process never sees a grant made after it asked (macOS caches the
        # answer), so exit: the login service starts a new one 10 s later.
        raise MacintileError("no Accessibility permission")

    if args.config is None and not paths.config_file().exists():
        write_default(paths.config_file())

        log.info("wrote the default config to %s", paths.config_file())

    config = load(args.config)

    log.info("macintile %s", version())
    log.info("config: %s", config.path or "(built-in default)")
    log.info("log file: %s", log_file)

    from macintile.core.manager import WindowManager

    WindowManager(config).run()
