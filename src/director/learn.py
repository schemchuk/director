"""Learn from the web (T10) and from the numbers (T11), spec F6, ADR 006: candidate lessons.

The job `learn-web` (`prompts/learn-web.md`, answer schema `prompts/learn-web.schema.json`)
runs through the brain's runner with only web search and fetch. Its input is the director's
knowledge as it stands in the checkout lessons go into (rules, styles, craft notes), the
check primitives with their parameters, the example format, and the lessons already kept or
dropped. It answers with candidate lessons, each with the URL it learned from.

Each candidate goes through `lessons` on its own: refused (bad lesson), dropped (a test
failed) or kept (one commit, pushed). The report says what was learned, from where, what
changed and how to roll it back; it is printed and written next to the drop log.

The job `learn-numbers` (T11) runs with no tools on the platform numbers and the producer's
findings (`director.numbers`), only for styles with the sample; below it the model is not
asked. A numbers lesson names as `source` one of the reels or findings it was given.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from brain.claude import Job

from director import check, lessons, live, numbers, wanted, work
from director.direct import Asker

JOB = Job("learn-web", tools=("WebSearch", "WebFetch"), timeout=30 * 60)
NUMBERS_JOB = Job("learn-numbers", timeout=20 * 60)
WORK_JOB = Job("learn-work", timeout=20 * 60)
MAX_CANDIDATES = 5
DAILY_WEB = 2  # the daily run's web round: at most this many lessons (T21)
RECENT_DAYS = 7
MIN_REELS = numbers.MIN_REELS  # `Round.numbers` hides the module inside the class
SOURCE_SCHEMES = ("https://", "http://")
SAMPLE_EXAMPLE = "examples/rules/total-length/pass/sample.json"

Apply = Callable[[lessons.Lesson, Path], lessons.Outcome]


@dataclass
class Result:
    """What became of one candidate: kept, dropped or refused, and why."""

    id: str
    title: str
    source: str
    state: str  # "kept", "dropped" or "refused"
    commit: str | None = None
    problems: list[str] = field(default_factory=list)
    warning: str | None = None

    @property
    def rollback(self) -> str | None:
        return f"director lessons rollback {self.id}" if self.state == "kept" else None


@dataclass
class Round:
    """One round of learning: when, on what topic, what the model noted, each result."""

    at: datetime
    topic: str | None
    notes: str
    results: list[Result]
    report_path: Path | None = None
    kind: str = "web"  # "web", "numbers" or "work"
    numbers: str | None = None  # what the numbers round read and let through
    progress: dict[str, int] = field(default_factory=dict)  # numbers: reels a style (T21)
    minimum: int = MIN_REELS
    rates: list[str] = field(default_factory=list)  # work: first-answer pass a style (T22)
    work_lessons: list[str] = field(default_factory=list)  # work: before and 7 days after
    wanted_new: list[str] = field(default_factory=list)  # web: checks first asked (T23)
    wanted_again: list[str] = field(default_factory=list)  # web: checks asked again

    def count(self, state: str) -> int:
        return sum(r.state == state for r in self.results)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "at": self.at.isoformat(timespec="seconds"),
            "numbers": self.numbers,
            "progress": self.progress,
            "minimum": self.minimum,
            "rates": self.rates,
            "work_lessons": self.work_lessons,
            "wanted_new": self.wanted_new,
            "wanted_again": self.wanted_again,
            "topic": self.topic,
            "notes": self.notes,
            "report": str(self.report_path) if self.report_path else None,
            "results": [asdict(r) | {"rollback": r.rollback} for r in self.results],
        }


PER_CALL = ("avoid", "sounds_from", "moves_from", "places_from")


def _primitives() -> str:
    lines = []
    for name, fn in sorted(check.PRIMITIVES.items()):
        if name in PER_CALL:  # per call only, never a rule file
            continue
        params = [
            f"{p.name}={p.default!r}"
            for p in inspect.signature(fn).parameters.values()
            if p.kind is inspect.Parameter.KEYWORD_ONLY
        ]
        doc = " ".join((fn.__doc__ or "").split())
        lines.append(f"- `{name}`({', '.join(params)}): {doc}")
    return "\n".join(lines)


def _files(root: Path, folder: str) -> str:
    parts = []
    for path in sorted((root / folder).rglob("*")):
        if path.is_file():
            text = path.read_text(encoding="utf-8").rstrip()
            parts.append(f"## {path.relative_to(root)}\n\n````\n{text}\n````")
    return "\n\n".join(parts)


def _examples(root: Path) -> str:
    return "\n".join(
        f"- {p.relative_to(root)}" for p in sorted((root / "examples").rglob("*.json"))
    )


def _past(root: Path) -> str:
    entries = lessons.history(root) + [e | {"state": "dropped"} for e in lessons.dropped(root)]
    lines = [f"- {e['id']} [{e['state']}]: {e['title']} ({e['source']})" for e in entries]
    return "\n".join(lines) or "none yet"


def _when(entry: dict[str, Any]) -> datetime | None:
    try:
        at = datetime.fromisoformat(str(entry.get("date") or entry.get("at") or ""))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def recent(root: Path, now: datetime, days: int = RECENT_DAYS) -> list[dict[str, Any]]:
    """The lessons kept, rolled back or dropped in the last days, newest first."""
    since = now - timedelta(days=days)
    entries = lessons.history(root) + [e | {"state": "dropped"} for e in lessons.dropped(root)]
    found = [(at, e) for e in entries if (at := _when(e)) is not None and at >= since]
    return [e for _, e in sorted(found, key=lambda p: p[0], reverse=True)]


def _topics(root: Path, now: datetime) -> str:
    lines = [f"- {e['title']} [{e['state']}]" for e in recent(root, now)]
    return "\n".join(lines) or "none"


def task(
    root: Path,
    topic: str | None = None,
    limit: int = MAX_CANDIDATES,
    now: datetime | None = None,
) -> str:
    """The input of the web job: what to look for, the topics of the last days' lessons
    not to repeat, and the knowledge it may change."""
    return _task(
        root,
        [
            f"Topic: {topic}" if topic else "Topic: your choice, where the knowledge is thinnest.",
            f"Answer with at most {limit} candidate lessons; fewer, or none, is fine.",
            f"# Topics of the last {RECENT_DAYS} days' lessons (do not repeat one; take another)",
            _topics(root, now or datetime.now(UTC)),
        ],
    )


def numbers_task(root: Path, found: numbers.Numbers, limit: int = MAX_CANDIDATES) -> str:
    """The input of the numbers job: the numbers by style, and the knowledge it may change."""
    return _task(
        root,
        [
            f"Answer with at most {limit} candidate lessons; fewer, or none, is fine.",
            "# The numbers",
            numbers.summary(found),
        ],
    )


def _task(root: Path, head: list[str]) -> str:
    sample = (root / SAMPLE_EXAMPLE).read_text(encoding="utf-8").rstrip()
    parts = [
        "# This round",
        *head,
        "# Check primitives (code; a rule names one and sets its parameters)",
        _primitives(),
        "# Lessons already kept, rolled back or dropped (do not repeat them; take a new id)",
        _past(root),
        "# The knowledge as it stands",
        _files(root, "knowledge"),
        "# The examples that exist (each must still meet its verdict after your lesson)",
        _examples(root),
        f"# One example file, for its format: {SAMPLE_EXAMPLE}",
        f"````json\n{sample}\n````",
    ]
    return "\n\n".join(parts) + "\n"


def _refused(doc: Any, n: int, why: str) -> Result:
    doc = doc if isinstance(doc, dict) else {}
    return Result(
        str(doc.get("id") or f"candidate-{n}"),
        " ".join(str(doc.get("title") or "?").split()),
        str(doc.get("source") or "?"),
        "refused",
        problems=[why],
    )


Sourced = Callable[[str], str | None]  # why a lesson's source is refused, or None


def _url(source: str) -> str | None:
    if source.startswith(SOURCE_SCHEMES) and " " not in source:
        return None
    return "`source` must be the URL it was learned from"


def _candidate(doc: Any, n: int, sourced: Sourced = _url) -> lessons.Lesson | Result:
    """A lesson from one candidate of the answer, or why it is refused."""
    try:
        lesson = lessons.parse(doc, f"candidate {n}")
    except lessons.LessonError as err:
        return _refused(doc, n, str(err))
    why = sourced(lesson.source)
    return _refused(doc, n, f"candidate {n}: {why}") if why else lesson


def _applied(lesson: lessons.Lesson, root: Path, apply: Apply) -> Result:
    try:
        outcome = apply(lesson, root)
    except (lessons.LessonError, live.LiveError) as err:
        return Result(lesson.id, lesson.title, lesson.source, "refused", problems=[str(err)])
    state = "kept" if outcome.kept else "dropped"
    return Result(
        lesson.id,
        lesson.title,
        lesson.source,
        state,
        outcome.commit,
        outcome.problems,
        outcome.warning,
    )


def learn_web(
    asker: Asker,
    root: Path | None = None,
    *,
    topic: str | None = None,
    limit: int = MAX_CANDIDATES,
    apply: Apply | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    write: bool = True,
) -> Round:
    """One round: ask the web job, put each candidate through the lessons, write the report."""
    root = root or lessons.default_root()
    lessons.ready(root)  # refuse before a long model run, and read the pulled knowledge
    started = now()
    answer = asker.ask(JOB, task(root, topic, limit, started))
    done = Round(started, topic, _notes(answer), _results(answer, root, limit, apply, _url))
    try:
        done.wanted_new, done.wanted_again = wanted.add(root, wanted.asked(answer), started)
    except wanted.WantedError as err:
        done.notes += f" The wanted checks were not written: {err}"
    if write:
        done.report_path = _write(root, done)
    return done


def learn_numbers(
    asker: Asker,
    root: Path | None = None,
    *,
    config: Path | None = None,
    limit: int = MAX_CANDIDATES,
    minimum: int = numbers.MIN_REELS,
    apply: Apply | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    write: bool = True,
) -> Round:
    """One round from the numbers: read and join them, ask only when a style has the sample
    or a finding is usable, put each candidate through the lessons, write the report."""
    root = root or lessons.default_root()
    lessons.ready(root)
    started = now()
    found = read_numbers(root, config, minimum)
    if not found.sources():
        notes = "No style has the sample and no finding joins to one: the model was not asked."
        done = Round(started, None, notes, [], kind="numbers", numbers=found.gate())
        done.progress, done.minimum = found.progress(), found.minimum
    else:
        allowed = found.sources()

        def sourced(source: str) -> str | None:
            return None if source in allowed else "`source` must be a reel or finding it was given"

        answer = asker.ask(NUMBERS_JOB, numbers_task(root, found, limit))
        results = _results(answer, root, limit, apply, sourced)
        done = Round(started, None, _notes(answer), results, kind="numbers", numbers=found.gate())
        done.progress, done.minimum = found.progress(), found.minimum
    if write:
        done.report_path = _write(root, done)
    return done


def work_task(root: Path, entries: list[dict[str, Any]], now: datetime, limit: int) -> str:
    """The input of the work job: the week's plans and the rules they failed first."""
    return _task(
        root,
        [
            f"Answer with at most {limit} candidate lessons; fewer, or none, is fine.",
            "# The director's own work, the last 7 days",
            work.summary(entries, now),
        ],
    )


def learn_work(
    asker: Asker,
    root: Path | None = None,
    *,
    limit: int = MAX_CANDIDATES,
    threshold: int = work.THRESHOLD,
    apply: Apply | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    write: bool = True,
) -> Round:
    """One round from its own work (T22): the last 7 days of `direct`; a rule that failed
    the first answer in `threshold` plans makes the model asked, else it is not."""
    root = root or lessons.default_root()
    lessons.ready(root)
    started = now()
    entries = work.week(started)
    found = work.candidates(entries, threshold)
    passed, total = work.first_pass(entries)
    seen = f"{total} plan(s) in {work.DAYS} days, {passed} passed on the first answer"
    if not found:
        notes = (
            f"No rule failed the first answer in {threshold} plans of the last {work.DAYS} "
            "days: the model was not asked."
        )
        done = Round(started, None, notes, [], kind="work", numbers=seen)
    else:
        allowed = {f"work:{pid}" for ids in found.values() for pid in ids}

        def sourced(source: str) -> str | None:
            return None if source in allowed else "`source` must be work:<a plan id it was given>"

        answer = asker.ask(WORK_JOB, work_task(root, entries, started, limit))
        results = _results(answer, root, limit, apply, sourced)
        done = Round(started, None, _notes(answer), results, kind="work", numbers=seen)
    git_dir = reports_dir(root).parent.parent
    kept = [r.id for r in done.results if r.state == "kept"]
    store = work.remember(git_dir, started, entries, kept)
    done.rates = work.rate_lines(work.rates(entries, started))
    done.work_lessons = work.lesson_lines(store)
    if write:
        done.report_path = _write(root, done)
    return done


def read_numbers(
    root: Path, config: Path | None = None, minimum: int = numbers.MIN_REELS
) -> numbers.Numbers:
    """The numbers joined to the styles of this checkout; findings learned from before left out."""
    found = numbers.read(numbers.config_path(config), styles(root), minimum)
    past = {e["source"] for e in lessons.history(root) + lessons.dropped(root)}
    found.findings = [f for f in found.findings if f.source not in past]
    return found


def styles(root: Path) -> list[str]:
    """The style ids of the checkout lessons go into."""
    return [p.stem for p in (root / "knowledge" / "styles").glob("*.yaml")]


def _notes(answer: dict[str, Any]) -> str:
    return " ".join(str(answer.get("notes") or "").split())


def _results(
    answer: dict[str, Any], root: Path, limit: int, apply: Apply | None, sourced: Sourced
) -> list[Result]:
    run = apply or (lambda lesson, where: lessons.apply(lesson, where))
    results = []
    for n, doc in enumerate(answer.get("candidates") or [], 1):
        if n > limit:
            results.append(_refused(doc, n, f"over the limit of {limit} candidates a round"))
            continue
        made = _candidate(doc, n, sourced)
        results.append(made if isinstance(made, Result) else _applied(made, root, run))
    return results


def report(done: Round) -> str:
    """The round in short text for him: learned, from where, changed, how to roll back."""
    head = f"Learning from the {done.kind}, {done.at:%Y-%m-%d %H:%M} UTC" + (
        f", topic: {done.topic}" if done.topic else ""
    )
    lines = [
        head,
        *([f"{done.kind.capitalize()}: {done.numbers}"] if done.numbers else []),
        *numbers.progress_lines(done.progress, done.minimum),
        *(["First answer passed:", *done.rates] if done.rates else []),
        *(
            ["Work lessons, first-answer pass before and after:", *done.work_lessons]
            if done.work_lessons
            else []
        ),
        f"Kept {done.count('kept')}, dropped {done.count('dropped')}, "
        f"refused {done.count('refused')}.",
    ]
    if not done.results:
        lines.append("No candidate lessons this round.")
    for title, state in (("Kept", "kept"), ("Dropped", "dropped"), ("Refused", "refused")):
        found = [r for r in done.results if r.state == state]
        if not found:
            continue
        lines += ["", f"{title}:"]
        for r in found:
            lines.append(f"- {r.id}: {r.title}")
            lines.append(f"  source: {r.source}")
            if r.commit:
                lines.append(f"  commit: {r.commit[:7]}; roll back: {r.rollback}")
            if r.problems:
                lines.append(f"  why: {r.problems[0]}")
            if r.warning:
                lines.append(f"  note: {r.warning}")
    if done.wanted_new or done.wanted_again:
        lines += [
            "",
            f"Wanted checks ({wanted.PATH}): new {', '.join(done.wanted_new) or 'none'}; "
            f"asked again {', '.join(done.wanted_again) or 'none'}.",
        ]
    if done.notes:
        lines += ["", f"Notes: {done.notes}"]
    return "\n".join(lines) + "\n"


def reports_dir(root: Path) -> Path:
    """Reports live in the git folder, beside the drop log: never in the checkout's tree."""
    return Path(live.git(root, "rev-parse", "--absolute-git-dir")) / "director" / "reports"


def _write(root: Path, done: Round) -> Path:
    folder = reports_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"learn-{done.kind}-{done.at:%Y%m%dT%H%M%SZ}.md"
    path.write_text(report(done), encoding="utf-8")
    return path
