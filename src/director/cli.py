"""Command line entry point: `director`."""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from brain.claude import ClaudeError

from director import __version__, check, contracts, direct, knowledge, live, resources

AVOID_HELP = "keep these out of the plan, e.g. angle:overhead,pov or move:crane,orbit (repeatable)"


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
    run.add_argument("--style", help="check by this style, not the one the plan names")
    run.add_argument("--json", action="store_true", help="print the verdict as JSON")
    run.add_argument(
        "--avoid", action="append", default=[], metavar="FIELD:VALUES", help=AVOID_HELP
    )
    make = commands.add_parser("direct", help="turn a script into a checked shot plan")
    make.add_argument("script", type=Path)
    make.add_argument("--style", help="the style to direct in; default: the script's style")
    make.add_argument("--contract", default="v1", help="the shotplan major to write (v1)")
    make.add_argument("--out", type=Path, help="also write the plan to this file")
    make.add_argument(
        "--avoid", action="append", default=[], metavar="FIELD:VALUES", help=AVOID_HELP
    )
    styles = commands.add_parser("styles", help="list the styles of the catalogue")
    styles.add_argument("--json", action="store_true", help="print the catalogue as JSON")
    commands.add_parser("where", help="show which clone runs and whether it is the live one")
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


def _avoid(text: Sequence[str]) -> tuple[check.Rule, ...] | None:
    """The `--avoid` rule as a tuple (empty without it); None after an error message."""
    try:
        rule = check.avoid_rule(text)
    except ValueError as err:
        print(f"director: {err}", file=sys.stderr)
        return None
    return () if rule is None else (rule,)


def _check(
    plan_path: Path, script_path: Path, style_id: str | None, as_json: bool, avoid: Sequence[str]
) -> int:
    extra = _avoid(avoid)
    if extra is None:
        return 2
    try:
        contracts.validate_file("plan", plan_path, script_path)
        plan = contracts.load(plan_path)
        style = knowledge.style(style_id or plan["style"])
        rules = style.ruleset(knowledge.rules()) + list(extra)
    except contracts.ContractError as err:
        print(f"{err.source}: invalid", file=sys.stderr)
        for problem in err.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2
    except knowledge.KnowledgeError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    failures = check.run(plan, contracts.load(script_path), rules)
    if as_json:
        verdict = {"ok": not failures, "style": style.id, "rules": [r.id for r in rules]}
        verdict["failures"] = [f.as_dict() for f in failures]
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
    elif failures:
        print(f"{plan_path}: fail ({style.id})")
        for failure in failures:
            print(f"  - {failure}")
    else:
        print(f"{plan_path}: pass ({style.id}, {len(rules)} rules)")
    return 1 if failures else 0


def _direct(
    script_path: Path,
    style_id: str | None,
    major: str,
    out: Path | None,
    asker: direct.Asker,
    avoid: Sequence[str] = (),
) -> int:
    extra = _avoid(avoid)
    if extra is None:
        return 2
    try:
        warning = live.before_direct()
    except live.LiveError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    if warning:
        print(f"director: {warning}", file=sys.stderr)
    try:
        contracts.validate_file("script", script_path)
        script = contracts.load(script_path)
        contract = contracts.pick({"contract": f"shotplan/{major}"}, "shotplan", "--contract")
        style_id = style_id or script.get("style")
        if not style_id:
            print("director: the script names no style; give --style", file=sys.stderr)
            return 2
        knowledge.style(style_id)
    except contracts.ContractError as err:
        print(f"{err.source}: invalid", file=sys.stderr)
        for problem in err.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2
    except knowledge.KnowledgeError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    try:
        result = direct.direct(script, style_id, asker, contract=str(contract), extra=extra)
    except ClaudeError as err:
        print(f"director: {err}", file=sys.stderr)
        return 3
    if out is not None:
        out.write_text(json.dumps(result.plan, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    verdict = "pass" if result.ok else f"fail, {len(result.failures)} failure(s)"
    print(f"{result.plan['id']}: {verdict} after {result.tries} answer(s)", file=sys.stderr)
    return 0 if result.ok else 1


def _styles(as_json: bool) -> int:
    try:
        catalogue = knowledge.styles()
    except knowledge.KnowledgeError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps([asdict(s) for s in catalogue], ensure_ascii=False, indent=2))
        return 0
    for style in catalogue:
        print(f"{style.id}: {style.name}. {style.summary}")
    return 0


def _where() -> int:
    root = resources.repo_dir()
    if not live.is_live(root):
        print(f"{root} (dev checkout; the live clone is {live.home()})")
        return 0
    try:
        name = live.branch(root)
    except live.LiveError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    print(f"{root} (live clone, on {name})")
    return 0 if name == live.MAIN else 1


def main(argv: Sequence[str] | None = None, asker: direct.Asker | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.kind, args.file, args.script)
    if args.command == "check":
        return _check(args.plan, args.script, args.style, args.json, args.avoid)
    if args.command == "direct":
        return _direct(
            args.script, args.style, args.contract, args.out, asker or direct.claude(), args.avoid
        )
    if args.command == "styles":
        return _styles(args.json)
    if args.command == "where":
        return _where()
    parser.print_help(sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
