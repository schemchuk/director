"""Learn from the web (T10, spec F6, ADR 006): candidate lessons from the internet.

The job `learn-web` (`prompts/learn-web.md`, answer schema `prompts/learn-web.schema.json`)
runs through the brain's runner with only web search and fetch. Its input is the director's
knowledge as it stands in the checkout lessons go into (rules, styles, craft notes), the
check primitives with their parameters, the example format, and the lessons already kept or
dropped. It answers with candidate lessons, each with the URL it learned from.

Each candidate goes through `lessons` on its own: refused (bad lesson), dropped (a test
failed) or kept (one commit, pushed). The report says what was learned, from where, what
changed and how to roll it back; it is printed and written next to the drop log.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from brain.claude import Job

from director import check, lessons, live
from director.direct import Asker

JOB = Job("learn-web", tools=("WebSearch", "WebFetch"), timeout=30 * 60)
MAX_CANDIDATES = 5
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

    def count(self, state: str) -> int:
        return sum(r.state == state for r in self.results)

    def as_dict(self) -> dict[str, Any]:
        return {
            "at": self.at.isoformat(timespec="seconds"),
            "topic": self.topic,
            "notes": self.notes,
            "report": str(self.report_path) if self.report_path else None,
            "results": [asdict(r) | {"rollback": r.rollback} for r in self.results],
        }


def _primitives() -> str:
    lines = []
    for name, fn in sorted(check.PRIMITIVES.items()):
        if name == "avoid":  # per call only, never a rule file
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


def task(root: Path, topic: str | None = None, limit: int = MAX_CANDIDATES) -> str:
    """The input of the job: what to look for, and the knowledge it may change."""
    sample = (root / SAMPLE_EXAMPLE).read_text(encoding="utf-8").rstrip()
    parts = [
        "# This round",
        f"Topic: {topic}" if topic else "Topic: your choice, where the knowledge is thinnest.",
        f"Answer with at most {limit} candidate lessons; fewer, or none, is fine.",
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


def _candidate(doc: Any, n: int) -> lessons.Lesson | Result:
    """A lesson from one candidate of the answer, or why it is refused."""
    try:
        lesson = lessons.parse(doc, f"candidate {n}")
    except lessons.LessonError as err:
        return _refused(doc, n, str(err))
    if not lesson.source.startswith(SOURCE_SCHEMES) or " " in lesson.source:
        return _refused(doc, n, f"candidate {n}: `source` must be the URL it was learned from")
    return lesson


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
    run = apply or (lambda lesson, where: lessons.apply(lesson, where))
    started = now()
    answer = asker.ask(JOB, task(root, topic, limit))
    candidates = answer.get("candidates") or []
    results = []
    for n, doc in enumerate(candidates, 1):
        if n > limit:
            results.append(_refused(doc, n, f"over the limit of {limit} candidates a round"))
            continue
        made = _candidate(doc, n)
        results.append(made if isinstance(made, Result) else _applied(made, root, run))
    done = Round(started, topic, " ".join(str(answer.get("notes") or "").split()), results)
    if write:
        done.report_path = _write(root, done)
    return done


def report(done: Round) -> str:
    """The round in short text for him: learned, from where, changed, how to roll back."""
    head = f"Learning from the web, {done.at:%Y-%m-%d %H:%M} UTC" + (
        f", topic: {done.topic}" if done.topic else ""
    )
    lines = [
        head,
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
    if done.notes:
        lines += ["", f"Notes: {done.notes}"]
    return "\n".join(lines) + "\n"


def reports_dir(root: Path) -> Path:
    """Reports live in the git folder, beside the drop log: never in the checkout's tree."""
    return Path(live.git(root, "rev-parse", "--absolute-git-dir")) / "director" / "reports"


def _write(root: Path, done: Round) -> Path:
    folder = reports_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"learn-web-{done.at:%Y%m%dT%H%M%SZ}.md"
    path.write_text(report(done), encoding="utf-8")
    return path
