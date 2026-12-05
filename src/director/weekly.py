"""The weekly round of learning (T13, spec F6, F8): numbers first, then the web, one message.

`director learn` with no source runs the numbers round (T11) and then the web round (T10)
in the live clone, each on its own: a round that fails is named in the message and the
next one still runs. Both write their full reports into the git folder as before; he gets
one short message in Ukrainian through the director bot (T12): what was kept with its
source and rollback command, what was dropped or refused, and what broke.

The systemd user timer in `deploy/` starts it once a week and catches up after sleep.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from brain.claude import ClaudeError

from director import bot, learn, lessons, live, numbers
from director.direct import Asker

LIMIT = 4000  # Telegram takes 4096 characters a message
KINDS = {"numbers": "З цифр", "web": "З інтернету"}
FAILS = (lessons.LessonError, live.LiveError, numbers.NumbersError, ClaudeError)


@dataclass
class Week:
    """One weekly run: the rounds that ran and the ones that broke, with why."""

    at: datetime
    rounds: list[learn.Round] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)  # (kind, why)

    @property
    def ok(self) -> bool:
        return not self.failures

    def as_dict(self) -> dict[str, Any]:
        return {
            "at": self.at.isoformat(timespec="seconds"),
            "rounds": [r.as_dict() for r in self.rounds],
            "failures": [{"kind": k, "why": w} for k, w in self.failures],
        }


def run(
    asker: Asker,
    root: Path | None = None,
    *,
    config: Path | None = None,
    topic: str | None = None,
    limit: int = learn.MAX_CANDIDATES,
    apply: learn.Apply | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Week:
    """The numbers round, then the web round; a failure in one does not stop the other."""
    week = Week(now())
    steps: list[tuple[str, Callable[[], learn.Round]]] = [
        (
            "numbers",
            lambda: learn.learn_numbers(
                asker, root, config=config, limit=limit, apply=apply, now=now
            ),
        ),
        (
            "web",
            lambda: learn.learn_web(asker, root, topic=topic, limit=limit, apply=apply, now=now),
        ),
    ]
    for kind, step in steps:
        try:
            week.rounds.append(step())
        except FAILS as err:
            week.failures.append((kind, " ".join(str(err).split())))
    return week


def _round(done: learn.Round) -> list[str]:
    lines = [
        f"{KINDS.get(done.kind, done.kind)}: збережено {done.count('kept')}, "
        f"відкинуто тестами {done.count('dropped')}, не прийнято {done.count('refused')}."
    ]
    if done.kind == "numbers" and not done.results and done.numbers:
        lines.append("Модель не питали: замало роликів зі стилем і знахідок продюсера.")
    for r in done.results:
        if r.state == "kept":
            lines += [f"+ {r.title}", f"  джерело: {r.source}", f"  відкат: {r.rollback}"]
        else:
            why = f": {r.problems[0]}" if r.problems else ""
            lines.append(f"- {r.title}{why}")
    return lines


def message(week: Week) -> str:
    """The short text for him; cut to fit one Telegram message, the full reports named."""
    lines = [f"Навчання режисера, {week.at:%Y-%m-%d}."]
    for done in week.rounds:
        lines += ["", *_round(done)]
    for kind, why in week.failures:
        lines += ["", f"{KINDS.get(kind, kind)}: збій. {why}"]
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
