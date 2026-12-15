"""The weekly round (T13): numbers then the web, one message through the bot; a round that
fails is named and the other still runs."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from brain.claude import ClaudeError, Job

from director import learn, lessons, weekly
from director.cli import main
from test_bot import FakeChat
from test_learn import ANSWER, Recorded, apply, no_suite
from test_numbers import STYLES, producer, sampled


class ByJob:
    """A fake runner answering each job from its own recording; a job left out fails."""

    def __init__(self, answers: dict[str, dict[str, Any]]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        self.asked.append(job.name)
        if job.name not in self.answers:
            raise ClaudeError(f"{job.name}: timed out")
        return self.answers[job.name]


def web() -> dict[str, Any]:
    return {"learn-web": json.loads(ANSWER.read_text("utf-8"))}


@pytest.fixture(autouse=True)
def _styles(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(learn, "styles", lambda root: STYLES)


def _day(weekday: int) -> datetime:
    """Now moved forward to the next given weekday (0 Monday), 09:15 local, so the lessons
    the test keeps (dated now by git) fall in the run's last day."""
    at = datetime.now().astimezone()
    at += timedelta(days=(weekday - at.weekday()) % 7)
    return max(at.replace(hour=9, minute=15), datetime.now().astimezone()).astimezone(UTC)


def _weekday() -> datetime:
    """A day that is not Monday, within a day of now (git dates the lessons now)."""
    at = datetime.now().astimezone()
    return (at + timedelta(hours=12) if at.weekday() == 0 else at).astimezone(UTC)


def test_monday_tells_the_week_with_progress(repo: Path, tmp_path: Path) -> None:
    config = producer(tmp_path, sampled(3))
    asker = ByJob(web())
    monday = _day(0)
    week = weekly.run(asker, repo, config=config, apply=apply, now=lambda: monday)
    assert week.ok and week.monday
    assert [r.kind for r in week.rounds] == ["work", "numbers", "web"]
    assert asker.asked == ["learn-web"]  # below the sample the numbers model is not asked
    numbers_round = week.rounds[1]
    assert numbers_round.progress == {"action-ad": 0, "lively-comedy": 3}
    assert "lively-comedy: 3 of 10 reels with a plan and a curve" in learn.report(numbers_round)
    web_round = week.rounds[2]  # at most 2 a day: the rest of the answer is over the limit
    assert [r.state for r in web_round.results] == ["kept", "kept", *["refused"] * 3]
    assert weekly.worth_sending(week)
    text = weekly.message(week)
    assert text.startswith("Тиждень навчання режисера, ")
    assert "За 7 днів: збережено 2, відкинуто тестами 0, відкочено 0." in text
    assert "lively-comedy: 3 з 10 роликів із планом і кривою утримання" in text
    assert "action-ad: 0 з 10" in text
    assert "відкат: director lessons rollback tighter-length" in text
    assert "джерело: https://example.org/editing/length" in text
    assert "Повні звіти:" in text and "learn-web-" in text and "learn-numbers-" in text
    chat = FakeChat()
    weekly.send(week, chat)
    assert chat.sent == [(text.strip(), None)]


def test_a_weekday_speaks_only_of_a_kept_or_rolled_back_lesson(repo: Path, tmp_path: Path) -> None:
    config = producer(tmp_path, sampled(3))
    tuesday = _weekday()
    week = weekly.run(ByJob(web()), repo, config=config, apply=apply, now=lambda: tuesday)
    assert not week.monday and weekly.worth_sending(week)
    text = weekly.message(week)
    assert text.startswith("Режисер навчився, ")
    assert "+ A plan keeps closer to its length" in text and "Тиждень" not in text
    assert "роликів" not in text  # the progress waits for Monday
    quiet = {"learn-web": {"candidates": [], "notes": "nothing new"}}
    week = weekly.run(ByJob(quiet), repo, config=config, apply=apply, now=lambda: tuesday)
    assert week.kept_today() == [] and week.rolled_today() == []
    assert not weekly.worth_sending(week)
    assert "нового уроку немає" in weekly.message(week)
    lessons.rollback("tighter-length", repo, no_suite)
    week = weekly.run(ByJob(quiet), repo, config=config, apply=apply, now=lambda: tuesday)
    assert [e["id"] for e in week.rolled_today()] == ["tighter-length"]
    assert weekly.worth_sending(week)
    assert "↩ відкочено: A plan keeps closer to its length" in weekly.message(week)


def test_web_task_names_the_last_days_topics(repo: Path) -> None:
    learn.learn_web(Recorded(), repo, apply=apply)
    now = datetime.now(UTC)
    topics = learn.task(repo, now=now).split("# Topics of the last 7 days")[1]
    topics = topics.split("# Check primitives")[0]
    assert "- A plan keeps closer to its length [kept]" in topics
    assert "[dropped]" in topics  # a dropped lesson's topic is not taken again either
    later = learn.task(repo, now=now + timedelta(days=8))
    assert "# Topics of the last 7 days' lessons (do not repeat one; take another)\n\nnone" in (
        later
    )
    prompt = (Path(__file__).parents[1] / "prompts" / "learn-web.md").read_text("utf-8")
    assert "do not take one of them again" in prompt


def test_broken_days_are_counted_for_monday(repo: Path, tmp_path: Path) -> None:
    missing = tmp_path / "none.toml"
    quiet = {"learn-web": {"candidates": [], "notes": ""}}
    tuesday = _day(1)
    weekly.run(ByJob(quiet), repo, config=missing, apply=apply, now=lambda: tuesday)
    monday = tuesday + timedelta(days=6)
    week = weekly.run(ByJob(quiet), repo, config=missing, apply=apply, now=lambda: monday)
    assert week.broken_days == 2
    assert "Днів зі збоєм за тиждень: 2." in weekly.message(week)


def test_a_failed_round_is_named_and_the_other_runs(repo: Path, tmp_path: Path) -> None:
    missing = tmp_path / "none.toml"
    week = weekly.run(ByJob({}), repo, config=missing, apply=apply)
    assert not week.ok and [r.kind for r in week.rounds] == ["work"]  # no work: not asked
    assert [k for k, _ in week.failures] == ["numbers", "web"]
    text = weekly.message(week)
    assert "З цифр: збій" in text and "З інтернету: збій" in text and "timed out" in text
    week = weekly.run(ByJob(web()), repo, config=missing, apply=apply)
    assert [k for k, _ in week.failures] == ["numbers"]
    assert [r.kind for r in week.rounds] == ["work", "web"]


def test_long_message_fits_one_telegram_message(repo: Path, tmp_path: Path) -> None:
    monday = _day(0)
    config = producer(tmp_path, sampled(3))
    week = weekly.run(ByJob(web()), repo, config=config, apply=apply, now=lambda: monday)
    week.failures = [("web", "x" * 6000)]
    text = weekly.message(week)
    assert len(text) <= weekly.LIMIT and "…" in text and "Повні звіти:" in text


def test_cli_learn_sends_the_week(
    repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(lessons, "default_root", lambda: repo)
    config = str(producer(tmp_path, sampled(3)))
    chat = FakeChat()
    args = ["learn", "--producer", config]
    assert main(args, asker=ByJob(web()), suite=no_suite, chat=lambda: chat) == 0
    assert len(chat.sent) == 1 and chat.closed
    assert "+ A plan keeps closer to its length" in chat.sent[0][0]
    assert "sent" in capsys.readouterr().err
    quiet_day = FakeChat()
    nothing = ByJob({"learn-web": {"candidates": [], "notes": ""}})
    if datetime.now().astimezone().weekday() != 0:  # on a Monday the week is always told
        assert main(args, asker=nothing, suite=no_suite, chat=lambda: quiet_day) == 0
        assert quiet_day.sent == []
        assert "not sent" in capsys.readouterr().err
    quiet = FakeChat()
    run = ["learn", "--producer", config, "--no-send", "--json"]
    assert main(run, asker=ByJob({}), suite=no_suite, chat=lambda: quiet) == 2
    assert quiet.sent == []
    out = capsys.readouterr()
    assert json.loads(out.out)["failures"][0]["kind"] == "web"
    assert "the web round failed" in out.err
