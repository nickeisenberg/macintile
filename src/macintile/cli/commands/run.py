from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from macintile import instance, log_utils, paths, permission, version
from macintile.errors import MacintileError

if TYPE_CHECKING:
    from macintile.confreader import Config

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
    from macintile.confreader import write_default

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
        log.error("no Accessibility permission: %s", permission.holder())

        permission.explain()

        permission.ask()

        # A process never sees a grant made after it asked (macOS caches the
        # answer), so exit: the login service starts a new one 10 s later.
        raise MacintileError("no Accessibility permission")

    if args.config is None and not paths.config_file().exists():
        write_default(paths.config_file())

        log.info("wrote the default config to %s", paths.config_file())

    config = _load_config(args.config)

    log.info("macintile %s", version())
    log.info("config: %s", config.path or "(built-in default)")
    log.info("log file: %s", log_file)

    from macintile.core.manager import WindowManager

    try:
        WindowManager(config).run()
    except Exception:
        log.exception("macintile stopped on an error")

        sys.exit(1)  # logged; the login service starts it again


def _load_config(given: str | None) -> Config:
    """Load the config, or the default one in place of a broken one.

    A broken one is logged and shown in a notification, and the default config
    used in its place, like qtile: better than no window manager, and a reload
    reads the user's again. One given that doesn't exist is an error.
    """
    from macintile import confreader
    from macintile.native.notify import notify

    path = Path(given).expanduser() if given else paths.config_file()

    try:
        return confreader.load(given)
    except Exception as e:
        if not path.exists():
            raise

        known = isinstance(e, confreader.ConfigError)

        log.error(
            "broken config, using the default one until a reload: %s",
            e if known else repr(e),
            exc_info=not known,
        )

        notify(
            "Broken config: using the default", str(e) if known else repr(e)
        )

        return confreader.load_default(path)
