"""The weekly round (T13): numbers then the web, one message through the bot; a round that
fails is named and the other still runs."""

import json
from pathlib import Path
from typing import Any

import pytest
from brain.claude import ClaudeError, Job

from director import learn, lessons, weekly
from director.cli import main
from test_bot import FakeChat
from test_learn import ANSWER, apply, no_suite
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


def test_numbers_then_web_one_message(repo: Path, tmp_path: Path) -> None:
    config = producer(tmp_path, sampled(3))
    asker = ByJob(web())
    week = weekly.run(asker, repo, config=config, apply=apply)
    assert week.ok and [r.kind for r in week.rounds] == ["numbers", "web"]
    assert asker.asked == ["learn-web"]  # below the sample the numbers model is not asked
    text = weekly.message(week)
    assert text.startswith("Навчання режисера, ")
    assert "З цифр: збережено 0" in text and "Модель не питали" in text
    assert "З інтернету: збережено 2, відкинуто тестами 1, не прийнято 2." in text
    assert "відкат: director lessons rollback tighter-length" in text
    assert "джерело: https://example.org/editing/length" in text
    assert "Повні звіти:" in text and "learn-web-" in text and "learn-numbers-" in text
    chat = FakeChat()
    weekly.send(week, chat)
    assert chat.sent == [(text.strip(), None)]


def test_a_failed_round_is_named_and_the_other_runs(repo: Path, tmp_path: Path) -> None:
    missing = tmp_path / "none.toml"
    week = weekly.run(ByJob({}), repo, config=missing, apply=apply)
    assert not week.ok and week.rounds == []
    assert [k for k, _ in week.failures] == ["numbers", "web"]
    text = weekly.message(week)
    assert "З цифр: збій." in text and "З інтернету: збій. learn-web: timed out" in text
    week = weekly.run(ByJob(web()), repo, config=missing, apply=apply)
    assert [k for k, _ in week.failures] == ["numbers"]
    assert [r.kind for r in week.rounds] == ["web"]


def test_long_message_fits_one_telegram_message(repo: Path, tmp_path: Path) -> None:
    week = weekly.run(ByJob(web()), repo, config=producer(tmp_path, sampled(3)), apply=apply)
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
    assert "З інтернету: збережено 2" in chat.sent[0][0]
    assert "sent" in capsys.readouterr().err
    quiet = FakeChat()
    run = ["learn", "--producer", config, "--no-send", "--json"]
    assert main(run, asker=ByJob({}), suite=no_suite, chat=lambda: quiet) == 2
    assert quiet.sent == []
    out = capsys.readouterr()
    assert json.loads(out.out)["failures"][0]["kind"] == "web"
    assert "the web round failed" in out.err
