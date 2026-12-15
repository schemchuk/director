"""The daily round of learning (T13, T21, spec F6, F8): numbers first, then the web.

`director learn` with no source runs the round of its own work (T22), the numbers round
(T11) and then the web round (T10) in the live clone, each on its own: a round that fails
is named and the next one still runs. Each writes its full report into the git folder;
each run adds a line to `.git/director/days.jsonl`.

He hears of it through the director bot (T12), in Ukrainian: on Mondays the week (kept,
dropped and rolled back in 7 days, the numbers' progress a style, the days a round broke);
on other days only when a lesson was kept or rolled back, in one short message; else
nothing. The systemd user timer in `deploy/` starts it every day and catches up after sleep.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from brain.claude import ClaudeError

from director import bot, learn, lessons, live, numbers, wanted
from director.direct import Asker

LIMIT = 4000  # Telegram takes 4096 characters a message
KINDS = {"work": "З власної роботи", "numbers": "З цифр", "web": "З інтернету"}
FAILS = (lessons.LessonError, live.LiveError, numbers.NumbersError, ClaudeError)
DAY = timedelta(days=1)


@dataclass
class Week:
    """One daily run: the rounds that ran and the ones that broke, with why, and what the
    last 7 days hold (kept, rolled back, dropped lessons; days a round broke)."""

    at: datetime
    rounds: list[learn.Round] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)  # (kind, why)
    recent: list[dict[str, Any]] = field(default_factory=list)  # learn.recent, 7 days
    broken_days: int = 0  # past runs of the 7 days with a failed round
    wanted: list[str] = field(default_factory=list)  # checks first asked in 7 days (T23)

    @property
    def ok(self) -> bool:
        return not self.failures

    @property
    def monday(self) -> bool:
        return self.at.astimezone().weekday() == 0

    def kept_today(self) -> list[learn.Result]:
        return [r for done in self.rounds for r in done.results if r.state == "kept"]

    def rolled_today(self) -> list[dict[str, Any]]:
        """Lessons rolled back in the day before this run (by hand or by a session)."""
        return [
            e
            for e in self.recent
            if e.get("rolled_back") and self.at - _at(e["rolled_back"]) <= DAY
        ]

    def as_dict(self) -> dict[str, Any]:
        return {
            "at": self.at.isoformat(timespec="seconds"),
            "rounds": [r.as_dict() for r in self.rounds],
            "failures": [{"kind": k, "why": w} for k, w in self.failures],
            "recent": self.recent,
            "broken_days": self.broken_days,
            "wanted": self.wanted,
            "send": worth_sending(self),
        }


def _at(text: str) -> datetime:
    at = datetime.fromisoformat(text)
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def run(
    asker: Asker,
    root: Path | None = None,
    *,
    config: Path | None = None,
    topic: str | None = None,
    limit: int | None = None,
    apply: learn.Apply | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Week:
    """Its own work (T22), the numbers round, then the web round; a failure in one does not
    stop the next.
    The web round keeps at most `learn.DAILY_WEB` lessons unless `limit` says otherwise."""
    week = Week(now())
    steps: list[tuple[str, Callable[[], learn.Round]]] = [
        (
            "work",
            lambda: learn.learn_work(
                asker, root, limit=limit or learn.MAX_CANDIDATES, apply=apply, now=now
            ),
        ),
        (
            "numbers",
            lambda: learn.learn_numbers(
                asker,
                root,
                config=config,
                limit=limit or learn.MAX_CANDIDATES,
                apply=apply,
                now=now,
            ),
        ),
        (
            "web",
            lambda: learn.learn_web(
                asker, root, topic=topic, limit=limit or learn.DAILY_WEB, apply=apply, now=now
            ),
        ),
    ]
    for kind, step in steps:
        try:
            week.rounds.append(step())
        except FAILS as err:
            week.failures.append((kind, " ".join(str(err).split())))
    try:
        where = root or lessons.default_root()
        week.recent = learn.recent(where, week.at)
        week.broken_days = _days(where, week)
        first = (week.at - timedelta(days=learn.RECENT_DAYS)).astimezone().date()
        week.wanted = [f"{w.id}: {w.checks}" for w in wanted.since(where, first)]
    except live.LiveError as err:  # no checkout to read: the rounds above said so already
        if not week.failures:
            week.failures.append(("lessons", " ".join(str(err).split())))
    return week


def _days(root: Path, week: Week) -> int:
    """Log this run in `.git/director/days.jsonl`; the runs of the last 7 days that broke."""
    path = learn.reports_dir(root).parent / "days.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    past = []
    if path.is_file():
        past = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    entry = {
        "at": week.at.isoformat(timespec="seconds"),
        "kept": len(week.kept_today()),
        "failures": [k for k, _ in week.failures],
    }
    with path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    since = week.at - timedelta(days=learn.RECENT_DAYS)
    return sum(bool(e["failures"]) for e in [*past, entry] if _at(e["at"]) >= since)


def worth_sending(week: Week) -> bool:
    """Monday always; another day only when a lesson was kept or rolled back."""
    return week.monday or bool(week.kept_today() or week.rolled_today())


def _progress(week: Week) -> list[str]:
    done = next((r for r in week.rounds if r.kind == "numbers"), None)
    if done is None or not done.progress:
        return []
    return [
        f"{s}: {n} з {done.minimum} роликів із планом і кривою утримання"
        for s, n in done.progress.items()
    ]


def _rates(week: Week) -> list[str]:
    done = next((r for r in week.rounds if r.kind == "work"), None)
    if done is None or not done.rates:
        return []
    lines = ["Перша відповідь проходить (вчора, 7 днів):"]
    lines += [
        x.replace(": yesterday ", ": вчора ").replace(", 7 days ", ", 7 днів ") for x in done.rates
    ]
    lines += [
        x.replace(": before ", ": до уроку ")
        .replace(", after 7 days ", ", через 7 днів ")
        .replace("waits until", "чекає до")
        for x in done.work_lessons
    ]
    return lines


def _kept(r: learn.Result) -> list[str]:
    return [f"+ {r.title}", f"  джерело: {r.source}", f"  відкат: {r.rollback}"]


def _day(week: Week) -> list[str]:
    lines = [f"Режисер навчився, {week.at:%Y-%m-%d}."]
    for r in week.kept_today():
        lines += _kept(r)
    for e in week.rolled_today():
        lines.append(f"↩ відкочено: {e['title']}")
    if len(lines) == 1:  # a quiet day: this text goes only to the journal
        lines = [f"Режисер, {week.at:%Y-%m-%d}: нового уроку немає, нічого не відкочено."]
    rates = _rates(week)
    lines += ["", *rates] if rates else []
    for kind, why in week.failures:
        lines.append(f"{KINDS.get(kind, kind)}: збій. {why}")
    return lines


def _monday(week: Week) -> list[str]:
    kept = [e for e in week.recent if e["state"] == "kept"]
    rolled = [e for e in week.recent if e["state"] == "rolled back"]
    dropped = [e for e in week.recent if e["state"] == "dropped"]
    lines = [
        f"Тиждень навчання режисера, до {week.at:%Y-%m-%d}.",
        f"За {learn.RECENT_DAYS} днів: збережено {len(kept)}, відкинуто тестами "
        f"{len(dropped)}, відкочено {len(rolled)}.",
    ]
    for e in kept:
        lines += [f"+ {e['title']}", f"  джерело: {e['source']}", f"  відкат: {e['rollback']}"]
    for e in rolled:
        lines.append(f"↩ {e['title']}")
    for e in dropped:
        why = f": {e['problems'][0]}" if e.get("problems") else ""
        lines.append(f"- {e['title']}{why}")
    rates = _rates(week)
    if rates:
        lines += ["", *rates]
    progress = _progress(week)
    if progress:
        lines += ["", "Цифри (урок із цифр, коли стиль набере свої):", *progress]
    if week.wanted:
        lines += ["", f"Нові перевірки, яких бракує ({wanted.PATH}):", *week.wanted]
    if week.broken_days:
        lines += ["", f"Днів зі збоєм за тиждень: {week.broken_days}."]
    for kind, why in week.failures:
        lines += ["", f"{KINDS.get(kind, kind)}: збій сьогодні. {why}"]
    return lines


def message(week: Week) -> str:
    """The short text for him (the week on Mondays, else the day); cut to fit one Telegram
    message, the full reports named."""
    lines = _monday(week) if week.monday else _day(week)
    paths = [str(r.report_path) for r in week.rounds if r.report_path]
    tail = ["", "Повні звіти:", *paths] if paths else []
    text = "\n".join(lines)
    end = "\n".join(tail)
    room = LIMIT - len(end) - 2
    if len(text) > room:
        text = text[: room - 2].rstrip() + "\n…"
    return (text + "\n" + end).strip() + "\n"


def send(week: Week, chat: bot.Chat) -> int:
    """Send the message through the director bot; the message id."""
    return bot.send_report(chat, message(week))
