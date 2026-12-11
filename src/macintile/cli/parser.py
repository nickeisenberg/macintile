from __future__ import annotations

import argparse

from macintile import paths, version
from macintile.cli.commands import check, run, service

DESCRIPTION = "A tiling window manager for macOS, configured in Python."

EPILOG = """
Shell completion:

Add the following line to your ~/.zshrc (or ~/.bashrc):

    eval "$(register-python-argcomplete macintile)"

Then restart your shell or source the file.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="macintile",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-v", "--version", action="version", version=f"%(prog)s {version()}"
    )

    parser.add_argument(
        "-c",
        "--config",
        metavar="PATH",
        help=f"Config file to use (default: {paths.config_file()}).",
    )

    subparsers = parser.add_subparsers(required=True)

    run.register(subparsers)
    check.register(subparsers)
    service.register(subparsers)

    return parser
