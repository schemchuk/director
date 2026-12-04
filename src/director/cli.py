"""Command line entry point: `director`."""

import argparse
import sys
from collections.abc import Sequence

from director import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="director",
        description="Director of an AI video studio: script in, checked shot plan out.",
    )
    parser.add_argument("--version", action="version", version=f"director {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help(sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
