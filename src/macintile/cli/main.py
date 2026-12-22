from __future__ import annotations

import sys

import argcomplete

from macintile.cli.parser import build_parser
from macintile.errors import MacintileError


def main(argv: list[str] | None = None) -> None:
    """The `macintile` command."""
    parser = build_parser()

    argcomplete.autocomplete(parser)

    args = parser.parse_args(argv)

    try:
        args.func(args)
    except MacintileError as e:
        print(f"macintile: error: {e}", file=sys.stderr)
        sys.exit(1)
