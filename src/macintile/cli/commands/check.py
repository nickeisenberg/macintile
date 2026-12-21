from __future__ import annotations

import argparse

from macintile import instance, paths, permission
from macintile.errors import MacintileError


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "check",
        help="Check the permission, the config and the login service.",
        description=(
            "Check that macintile has the Accessibility permission and that "
            "the config loads, and show the log file and whether macintile "
            "starts at login. Exits 1 if something needs fixing."
        ),
    )
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> None:
    from macintile.confreader import ConfigError, load
    from macintile.native import autostart

    ok = permission.granted()

    if ok:
        print("Accessibility: granted")
    elif instance.is_running():
        # macOS checks the app that started us, here the terminal; the
        # running macintile has its own, or it would have quit
        print(
            "Accessibility: OK, macintile is running (not granted to "
            f"{permission.holder()}: needed only for `macintile run` there)"
        )

        ok = True
    else:
        permission.explain()

    try:
        config = load(args.config)

        layouts = ", ".join(layout.name for layout in config.layouts)
        print(
            f"Config: OK ({config.path or 'built-in default'}): "
            f"{len(config.keys)} keys, {len(config.groups)} groups, "
            f"layouts {layouts}"
        )
    except ConfigError as e:
        print(f"Config: {e}")

        ok = False

    if args.config is None and not paths.config_file().exists():
        print(f"  (the default is written to {paths.config_file()} on run)")

    print(f"Log file: {paths.log_file()}")

    enabled = "enabled" if autostart.is_enabled() else "not enabled"
    print(f"Login service: {enabled}")

    if not ok:
        raise MacintileError("check failed")
