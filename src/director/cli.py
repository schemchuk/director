"""Command line entry point: `director`."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from director import __version__, check, contracts, knowledge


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
    run = commands.add_parser("check", help="pass or fail a plan by the direction rules")
    run.add_argument("plan", type=Path)
    run.add_argument("--script", type=Path, required=True, help="the script of the plan")
    run.add_argument("--json", action="store_true", help="print the verdict as JSON")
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


def _check(plan_path: Path, script_path: Path, as_json: bool) -> int:
    try:
        contracts.validate_file("plan", plan_path, script_path)
        rules = knowledge.rules()
    except contracts.ContractError as err:
        print(f"{err.source}: invalid", file=sys.stderr)
        for problem in err.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2
    except knowledge.KnowledgeError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    failures = check.run(contracts.load(plan_path), contracts.load(script_path), rules)
    if as_json:
        verdict = {"ok": not failures, "rules": [r.id for r in rules]}
        verdict["failures"] = [f.as_dict() for f in failures]
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
    elif failures:
        print(f"{plan_path}: fail")
        for failure in failures:
            print(f"  - {failure}")
    else:
        print(f"{plan_path}: pass ({len(rules)} rules)")
    return 1 if failures else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.kind, args.file, args.script)
    if args.command == "check":
        return _check(args.plan, args.script, args.json)
    parser.print_help(sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
