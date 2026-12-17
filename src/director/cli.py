"""Command line entry point: `director`."""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from brain.claude import ClaudeError
from brain.telegram import TelegramError

from director import (
    __version__,
    api,
    bot,
    check,
    contracts,
    direct,
    learn,
    lessons,
    live,
    numbers,
    resources,
    skills,
    weekly,
    work,
)

AVOID_HELP = "keep these out of the plan, e.g. angle:overhead,pov or move:crane,orbit (repeatable)"
SOUNDS_HELP = "the project's sound ids; every plan sound is one of them, e.g. knock,plate-scrape"
MOVES_HELP = "the project's movement ids; every plan movement is one of them, e.g. walk,head_shake"
PLACES_HELP = "YAML file of the project's places (id, about); every shot gets one of them"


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
    run.add_argument("--sounds", action="append", default=[], metavar="IDS", help=SOUNDS_HELP)
    run.add_argument("--moves", action="append", default=[], metavar="IDS", help=MOVES_HELP)
    run.add_argument("--places", type=Path, metavar="FILE", help=PLACES_HELP)
    make = commands.add_parser("direct", help="turn a script into a checked shot plan")
    make.add_argument("script", type=Path)
    make.add_argument("--style", help="the style to direct in; default: the script's style")
    make.add_argument("--contract", default="v1", help="the shotplan major to write (v1)")
    make.add_argument("--out", type=Path, help="also write the plan to this file")
    make.add_argument(
        "--avoid", action="append", default=[], metavar="FIELD:VALUES", help=AVOID_HELP
    )
    make.add_argument("--sounds", action="append", default=[], metavar="IDS", help=SOUNDS_HELP)
    make.add_argument("--moves", action="append", default=[], metavar="IDS", help=MOVES_HELP)
    make.add_argument("--places", type=Path, metavar="FILE", help=PLACES_HELP)
    make.add_argument(
        "--reuse",
        nargs=2,
        action="append",
        default=[],
        type=Path,
        metavar=("PLAN", "SCRIPT"),
        help="a reel's stored plan and its script: the long script's part kept from that "
        "reel keeps the plan's shots (several allowed)",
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
    study = commands.add_parser(
        "learn",
        help="learn: its work, numbers, the web, told to him when worth it (or one source)",
        description="With no source: the daily round (its own work, the numbers, the web) in "
        "the clone lessons go into; through the director bot he hears the week on Mondays, "
        "and on other days only of a lesson kept or rolled back.",
    )
    study.add_argument("--topic", help="for the web round: what to look for")
    study.add_argument(
        "--limit",
        type=int,
        help=f"most candidates a round (default: numbers {learn.MAX_CANDIDATES}, "
        f"web {learn.DAILY_WEB})",
    )
    study.add_argument("--producer", type=Path, help="the producer's config/projects.toml")
    study.add_argument("--no-send", action="store_true", help="print the message, send nothing")
    study.add_argument("--json", action="store_true", help="print the week as JSON")
    source = study.add_subparsers(dest="source")
    web = source.add_parser("web", help="learn from the web (claude -p with web tools only)")
    web.add_argument("--topic", help="what to look for; left out, the model chooses")
    web.add_argument(
        "--limit", type=int, default=learn.MAX_CANDIDATES, help="most candidates a round"
    )
    web.add_argument("--json", action="store_true", help="print the round as JSON")
    own = source.add_parser(
        "work", help="learn from its own work: the last 7 days of direct (no tools)"
    )
    own.add_argument(
        "--limit", type=int, default=learn.MAX_CANDIDATES, help="most candidates a round"
    )
    own.add_argument(
        "--summary", action="store_true", help="print the week's work; no model, no lesson"
    )
    own.add_argument("--json", action="store_true", help="print the round as JSON")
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
    send = commands.add_parser("send", help="send him a report or a proposal in Telegram")
    what = send.add_subparsers(dest="what", required=True)
    rep = what.add_parser("report", help="a short message, no buttons")
    rep.add_argument("file", nargs="?", type=Path, help="the text; default: stdin")
    prop = what.add_parser("proposal", help="a message with так / ні; open 7 days, then no")
    prop.add_argument("--title", required=True)
    prop.add_argument("file", nargs="?", type=Path, help="the text; default: stdin")
    prop.add_argument("--json", action="store_true", help="print the proposal as JSON")
    quiz = commands.add_parser(
        "ask", help="ask him in the bot: one question and the answers that work, as buttons"
    )
    quiz.add_argument("question", help="context lines, then the question ending with '?'")
    quiz.add_argument("options", nargs="+", help="2-4 answers, each up to 40 characters")
    quiz.add_argument("--silence", help="the answer 7 days of silence mean (one of them)")
    quiz.add_argument("--json", action="store_true", help="print the question as JSON")
    tg = commands.add_parser("bot", help="the director bot: serve or show proposals")
    tg_act = tg.add_subparsers(dest="action", required=True)
    tg_act.add_parser("serve", help="long-poll Telegram (the systemd user service)")
    shown_p = tg_act.add_parser(
        "proposals",
        help="list proposals and questions; with an id: exit 0 yes or answered, 1 no or "
        "expired, 4 open",
    )
    shown_p.add_argument("id", nargs="?")
    shown_p.add_argument("--json", action="store_true", help="print as JSON")
    grow = commands.add_parser("skills", help="find, add (check and vendor) or list skills")
    grow_act = grow.add_subparsers(dest="action", required=True)
    look = grow_act.add_parser("find", help="look for a skill for a need; vendor or propose")
    look.add_argument("need", help="the capability the director lacks, in words")
    vend = grow_act.add_parser("add", help="check one skill and vendor it when clean")
    vend.add_argument("source", help="https:// git URL or a local folder of the repository")
    vend.add_argument("--path", default="", help="the folder of SKILL.md in the repository")
    vend.add_argument("--ref", help="commit, tag or branch to pin (default: its head)")
    for sub in (look, vend):
        sub.add_argument("--no-send", action="store_true", help="print, send nothing to him")
    listed = grow_act.add_parser("list", help="the vendored skills from skills.lock.yaml")
    for sub in (look, vend, listed):
        sub.add_argument("--json", action="store_true", help="print as JSON")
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
    plan_path: Path,
    script_path: Path,
    style_id: str | None,
    as_json: bool,
    avoid: Sequence[str],
    sounds: Sequence[str] = (),
    moves: Sequence[str] = (),
    places: Path | None = None,
) -> int:
    try:
        verdict = api.check_files(plan_path, script_path, style_id, avoid, sounds, moves, places)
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
    sounds: Sequence[str] = (),
    moves: Sequence[str] = (),
    places: Path | None = None,
    reuse: Sequence[tuple[Path, Path]] = (),
) -> int:
    try:
        directed = api.direct_file(
            script_path, asker, style_id, major, avoid, out, sounds, moves, places, reuse
        )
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


def _week(
    args: argparse.Namespace,
    asker: direct.Asker,
    apply: learn.Apply,
    chat: Callable[[], bot.Chat],
) -> int:
    week = weekly.run(asker, config=args.producer, topic=args.topic, limit=args.limit, apply=apply)
    if args.json:
        print(json.dumps(week.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(weekly.message(week), end="")
    for kind, why in week.failures:
        print(f"director: the {kind} round failed: {why}", file=sys.stderr)
    if args.no_send:
        return 0 if week.ok else 2
    if not weekly.worth_sending(week):
        print("not sent: no lesson kept or rolled back today, and not Monday", file=sys.stderr)
        return 0 if week.ok else 2
    try:
        telegram = chat()
        try:
            weekly.send(week, telegram)
        finally:
            close = getattr(telegram, "close", None)
            if close is not None:
                close()
    except (OSError, bot.BotError, TelegramError) as err:
        print(f"director: the report was not sent: {err}", file=sys.stderr)
        return 2
    print("sent", file=sys.stderr)
    return 0 if week.ok else 2


def _learn(
    args: argparse.Namespace,
    asker: direct.Asker,
    suite: lessons.Suite,
    chat: Callable[[], bot.Chat],
) -> int:
    def apply(lesson: lessons.Lesson, root: Path) -> lessons.Outcome:
        return lessons.apply(lesson, root, suite=suite)

    if args.source is None:
        return _week(args, asker, apply, chat)
    try:
        if args.source == "work" and args.summary:
            at = datetime.now(UTC)
            print(work.summary(work.week(at), at))
            return 0
        if args.source == "work":
            done = learn.learn_work(asker, limit=args.limit, apply=apply)
        elif args.source == "numbers" and args.summary:
            print(numbers.summary(learn.read_numbers(lessons.default_root(), args.producer)))
            return 0
        elif args.source == "numbers":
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


def _tell(chat: Callable[[], bot.Chat], text: str, proposal: dict[str, str] | None) -> int:
    """Send the skill report and the proposal, if any; 2 when sending failed."""
    try:
        telegram = chat()
        try:
            bot.send_report(telegram, text)
            if proposal:
                made = bot.send_proposal(
                    telegram, bot.Proposals(), proposal["title"], proposal["text"]
                )
                print(f"proposal {made.id}", file=sys.stderr)
        finally:
            close = getattr(telegram, "close", None)
            if close is not None:
                close()
    except (OSError, bot.BotError, TelegramError) as err:
        print(f"director: not sent: {err}", file=sys.stderr)
        return 2
    return 0


def _skills(
    args: argparse.Namespace,
    asker: Callable[[], direct.Asker],
    suite: lessons.Suite,
    chat: Callable[[], bot.Chat],
) -> int:
    if args.action == "list":
        found = skills.vendored(lessons.default_root())
        if args.json:
            print(json.dumps(found, ensure_ascii=False, indent=2))
        for e in [] if args.json else found:
            print(f"{e['name']} [{e['license']}] {e['source']} {e['path']} @ {e['commit'][:7]}")
        if not found and not args.json:
            print("no vendored skills yet")
        return 0
    try:
        if args.action == "find":
            done = skills.find(asker(), args.need, suite=suite)
            data, text, proposal = done.as_dict(), skills.find_report(done), done.proposal
            ok = done.kept is not None
        else:
            made = skills.add(asker(), args.source, args.path, ref=args.ref, suite=suite)
            data, text, ok = made.as_dict(), skills.report(made), made.state == "kept"
            proposal = (
                {"title": f"навичка {made.name}", "text": made.need.text()} if made.need else None
            )
    except skills.SkillError as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    except ClaudeError as err:
        print(f"director: the model failed: {err}", file=sys.stderr)
        return 3
    print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else text, end="\n")
    if not args.no_send and _tell(chat, text, proposal):
        return 2
    return 0 if ok else 1


def _read_text(file: Path | None) -> str:
    return file.read_text(encoding="utf-8") if file is not None else sys.stdin.read()


def _send(args: argparse.Namespace, chat: Callable[[], bot.Chat]) -> int:
    try:
        text = _read_text(args.file)
        telegram = chat()
        try:
            if args.what == "report":
                bot.send_report(telegram, text)
                print("sent")
                return 0
            proposal = bot.send_proposal(telegram, bot.Proposals(), args.title, text)
        finally:
            close = getattr(telegram, "close", None)
            if close is not None:
                close()
    except (OSError, bot.BotError, TelegramError) as err:
        print(f"director: {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(proposal.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(proposal.id)
    return 0


def _ask(args: argparse.Namespace, chat: Callable[[], bot.Chat]) -> int:
    try:
        bot.check_question(args.question, [o.strip() for o in args.options], args.silence)
        telegram = chat()
        try:
            asked = bot.ask(telegram, bot.Proposals(), args.question, args.options, args.silence)
        finally:
            close = getattr(telegram, "close", None)
            if close is not None:
                close()
    except (OSError, bot.BotError, TelegramError) as err:
        print(f"director: not asked: {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(asked.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(asked.id)
    return 0


def _proposals(proposal_id: str | None, as_json: bool) -> int:
    store = bot.Proposals()
    if proposal_id is not None:
        found = store.get(proposal_id)
        if found is None:
            print(f"director: no proposal {proposal_id}", file=sys.stderr)
            return 2
        if as_json:
            print(json.dumps(found.as_dict(), ensure_ascii=False, indent=2))
        else:
            answer = f" -> {found.answer}" if found.answer else ""
            print(f"{found.id} [{found.status}]: {found.title}{answer}")
        return {bot.YES: 0, bot.ANSWERED: 0, bot.OPEN: 4}.get(found.status, 1)
    every = store.all()
    if as_json:
        print(json.dumps([p.as_dict() for p in every], ensure_ascii=False, indent=2))
        return 0
    for p in every:
        answer = f" -> {p.answer}" if p.answer else ""
        print(f"{p.created[:10]} {p.id} [{p.status}]: {p.title}{answer}")
    if not every:
        print("no proposals yet")
    return 0


def main(
    argv: Sequence[str] | None = None,
    asker: direct.Asker | None = None,
    suite: lessons.Suite = lessons.pytest_suite,
    chat: Callable[[], bot.Chat] | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.kind, args.file, args.script)
    if args.command == "check":
        return _check(
            args.plan,
            args.script,
            args.style,
            args.json,
            args.avoid,
            args.sounds,
            args.moves,
            args.places,
        )
    if args.command == "direct":
        return _direct(
            args.script,
            args.style,
            args.contract,
            args.out,
            asker or direct.claude(),
            args.avoid,
            args.sounds,
            args.moves,
            args.places,
            [(plan, script) for plan, script in args.reuse],
        )
    if args.command == "styles":
        return _styles(args.json)
    if args.command == "lessons":
        return _lessons(
            args.action, getattr(args, "file", None), getattr(args, "id", None), args.json, suite
        )
    if args.command == "learn":
        return _learn(args, asker or direct.claude(), suite, chat or bot.telegram_chat)
    if args.command == "skills":
        return _skills(args, lambda: asker or direct.claude(), suite, chat or bot.telegram_chat)
    if args.command == "send":
        return _send(args, chat or bot.telegram_chat)
    if args.command == "ask":
        return _ask(args, chat or bot.telegram_chat)
    if args.command == "bot" and args.action == "serve":
        return bot.run_service()
    if args.command == "bot":
        return _proposals(args.id, args.json)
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
