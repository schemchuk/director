"""Command line entry point: `director`."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from brain.claude import ClaudeError

from director import (
    __version__,
    api,
    check,
    contracts,
    direct,
    learn,
    lessons,
    live,
    numbers,
    resources,
)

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
    learned = commands.add_parser("lessons", help="apply, list or roll back lessons")
    act = learned.add_subparsers(dest="action", required=True)
    put = act.add_parser("apply", help="apply a lesson file: kept if every test passes")
    put.add_argument("file", type=Path)
    put.add_argument("--json", action="store_true", help="print the outcome as JSON")
    shown = act.add_parser("list", help="kept, rolled back and dropped lessons")
    shown.add_argument("--json", action="store_true", help="print the lessons as JSON")
    back = act.add_parser("rollback", help="revert a kept lesson")
    back.add_argument("id")
    back.add_argument("--json", action="store_true", help="print the outcome as JSON")
    study = commands.add_parser("learn", help="one round of learning: candidate lessons")
    source = study.add_subparsers(dest="source", required=True)
    web = source.add_parser("web", help="learn from the web (claude -p with web tools only)")
    web.add_argument("--topic", help="what to look for; left out, the model chooses")
    web.add_argument(
        "--limit", type=int, default=learn.MAX_CANDIDATES, help="most candidates a round"
    )
    web.add_argument("--json", action="store_true", help="print the round as JSON")
    nums = source.add_parser(
        "numbers", help="learn from platform numbers and the producer's findings (no tools)"
    )
    nums.add_argument(
        "--producer", type=Path, help="the producer's config/projects.toml (default: its checkout)"
    )
    nums.add_argument(
        "--limit", type=int, default=learn.MAX_CANDIDATES, help="most candidates a round"
    )
    nums.add_argument(
        "--summary", action="store_true", help="print what would be learned from; no model"
    )
    nums.add_argument("--json", action="store_true", help="print the round as JSON")
    commands.add_parser("where", help="show which clone runs and whether it is the live one")
    commands.add_parser("mcp", help="run the plugin's MCP server on stdio")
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


def _report(err: api.InputError) -> int:
    for line in err.lines():
        print(line, file=sys.stderr)
    return 2


def _check(
    plan_path: Path, script_path: Path, style_id: str | None, as_json: bool, avoid: Sequence[str]
) -> int:
    try:
        verdict = api.check_files(plan_path, script_path, style_id, avoid)
    except api.InputError as err:
        return _report(err)
    if as_json:
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
    elif verdict["failures"]:
        print(f"{plan_path}: fail ({verdict['style']})")
        for failure in verdict["failures"]:
            print(f"  - {check.Failure(**failure)}")
    else:
        print(f"{plan_path}: pass ({verdict['style']}, {len(verdict['rules'])} rules)")
    return 0 if verdict["ok"] else 1


def _direct(
    script_path: Path,
    style_id: str | None,
    major: str,
    out: Path | None,
    asker: direct.Asker,
    avoid: Sequence[str] = (),
) -> int:
    try:
        directed = api.direct_file(script_path, asker, style_id, major, avoid, out)
    except api.InputError as err:
        return _report(err)
    except ClaudeError as err:
        print(f"director: {err}", file=sys.stderr)
        return 3
    if directed.warning:
        print(f"director: {directed.warning}", file=sys.stderr)
    result = directed.direction
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    verdict = "pass" if result.ok else f"fail, {len(result.failures)} failure(s)"
    print(f"{result.plan['id']}: {verdict} after {result.tries} answer(s)", file=sys.stderr)
    return 0 if result.ok else 1


def _styles(as_json: bool) -> int:
    try:
        catalogue = api.styles()
    except api.InputError as err:
        return _report(err)
    if as_json:
        print(json.dumps(catalogue, ensure_ascii=False, indent=2))
        return 0
    for style in catalogue:
        print(f"{style['id']}: {style['name']}. {style['summary']}")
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


def _outcome(outcome: lessons.Outcome, verb: str, as_json: bool) -> int:
    if as_json:
        print(json.dumps(lessons.as_dict(outcome), ensure_ascii=False, indent=2))
    elif outcome.kept:
        print(f"{outcome.id}: {verb} ({outcome.commit})")
    else:
        print(f"{outcome.id}: dropped")
        for problem in outcome.problems:
            print(f"  - {problem}")
    if outcome.warning:
        print(f"director: {outcome.warning}", file=sys.stderr)
    return 0 if outcome.kept else 1


def _lessons(
    action: str, file: Path | None, lesson_id: str | None, as_json: bool, suite: lessons.Suite
) -> int:
    try:
        if action == "apply" and file is not None:
            return _outcome(lessons.apply(lessons.load(file), suite=suite), "kept", as_json)
        if action == "rollback" and lesson_id is not None:
            return _outcome(lessons.rollback(lesson_id, suite=suite), "rolled back", as_json)
        kept, dropped = lessons.history(), lessons.dropped()
    except (lessons.LessonError, live.LiveError) as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps({"lessons": kept, "dropped": dropped}, ensure_ascii=False, indent=2))
        return 0
    for entry in kept:
        print(f"{entry['date'][:10]} {entry['id']} [{entry['state']}]: {entry['title']}")
        print(f"  source: {entry['source']}; undo: {entry['rollback']}")
    for entry in dropped:
        print(f"{entry['at'][:10]} {entry['id']} [dropped]: {entry['title']}")
        print(f"  why: {entry['problems'][0] if entry['problems'] else '?'}")
    if not kept and not dropped:
        print("no lessons yet")
    return 0


def _learn(args: argparse.Namespace, asker: direct.Asker, suite: lessons.Suite) -> int:
    def apply(lesson: lessons.Lesson, root: Path) -> lessons.Outcome:
        return lessons.apply(lesson, root, suite=suite)

    try:
        if args.source == "numbers" and args.summary:
            print(numbers.summary(learn.read_numbers(lessons.default_root(), args.producer)))
            return 0
        if args.source == "numbers":
            done = learn.learn_numbers(asker, config=args.producer, limit=args.limit, apply=apply)
        else:
            done = learn.learn_web(asker, topic=args.topic, limit=args.limit, apply=apply)
    except (lessons.LessonError, live.LiveError, numbers.NumbersError) as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    except ClaudeError as err:
        print(f"director: the model failed: {err}", file=sys.stderr)
        return 3
    if args.json:
        print(json.dumps(done.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(learn.report(done), end="")
        if done.report_path:
            print(f"report: {done.report_path}")
    return 0


def main(
    argv: Sequence[str] | None = None,
    asker: direct.Asker | None = None,
    suite: lessons.Suite = lessons.pytest_suite,
) -> int:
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
    if args.command == "lessons":
        return _lessons(
            args.action, getattr(args, "file", None), getattr(args, "id", None), args.json, suite
        )
    if args.command == "learn":
        return _learn(args, asker or direct.claude(), suite)
    if args.command == "where":
        return _where()
    if args.command == "mcp":
        from director import mcp_server  # the MCP SDK loads only for this command

        mcp_server.main()
        return 0
    parser.print_help(sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
