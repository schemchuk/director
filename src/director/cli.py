"""Command line entry point: `director`."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from director import __version__, contracts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="director",
        description="Director of an AI video studio: script in, checked shot plan out.",
    )
    parser.add_argument("--version", action="version", version=f"director {__version__}")
    commands = parser.add_subparsers(dest="command")
    check = commands.add_parser("validate", help="check a file against its contract")
    check.add_argument("kind", choices=sorted(contracts.KINDS))
    check.add_argument("file", type=Path)
    check.add_argument("--script", type=Path, help="for a plan: the script its shots must point at")
    return parser


def _validate(kind: str, file: Path, script: Path | None) -> int:
    if script is not None and kind != "plan":
        print("director: --script goes only with `validate plan`", file=sys.stderr)
        return 2
    try:
        contract = contracts.validate_file(kind, file, script)
    except contracts.ContractError as err:
        print(f"{err.source}: invalid", file=sys.stderr)
        for problem in err.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print(f"{file}: ok ({contract})")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.kind, args.file, args.script)
    parser.print_help(sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
