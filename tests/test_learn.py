"""Learn from the web (T10): recorded answers become kept, dropped or refused lessons, and
the report lists them with sources and rollback commands."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from brain.claude import Claude, Job, Run

from director import learn, lessons
from director.cli import main

ANSWER = Path(__file__).parent / "fixtures" / "learn" / "answer.json"
PROMPTS = Path(__file__).parents[1] / "prompts"


def no_suite(root: Path) -> list[str]:
    return []


def apply(lesson: lessons.Lesson, root: Path) -> lessons.Outcome:
    return lessons.apply(lesson, root, no_suite)


class Recorded:
    """A fake runner: the recorded answer, and what it was asked."""

    def __init__(self, answer: dict[str, Any] | None = None) -> None:
        self.answer = answer if answer is not None else json.loads(ANSWER.read_text("utf-8"))
        self.asked: list[tuple[Job, str]] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        self.asked.append((job, task))
        return self.answer


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def test_candidates_become_kept_dropped_and_refused_lessons(repo: Path) -> None:
    asker = Recorded()
    done = learn.learn_web(asker, repo, apply=apply)
    states = {r.id: r.state for r in done.results}
    assert states == {
        "tighter-length": "kept",
        "reaction-timing": "kept",
        "beats-per-second": "dropped",
        "faster-code": "refused",
        "no-url": "refused",
    }
    assert [e["id"] for e in lessons.history(repo)] == ["reaction-timing", "tighter-length"]
    assert [e["id"] for e in lessons.dropped(repo)] == ["beats-per-second"]
    assert _git(repo, "status", "--porcelain") == ""
    assert _git(repo, "rev-parse", "origin/main") == _git(repo, "rev-parse", "HEAD")
    assert (repo / "knowledge/craft/reaction-timing.md").is_file()
    by_id = {r.id: r for r in done.results}
    assert "beats_per_second" in by_id["beats-per-second"].problems[0]
    assert "never code" in by_id["faster-code"].problems[0]
    assert "URL" in by_id["no-url"].problems[0]


def test_report_lists_sources_and_rollback_commands(repo: Path) -> None:
    done = learn.learn_web(Recorded(), repo, apply=apply)
    text = learn.report(done)
    assert "Kept 2, dropped 1, refused 2." in text
    assert "roll back: director lessons rollback tighter-length" in text
    assert "roll back: director lessons rollback reaction-timing" in text
    assert "source: https://example.org/editing/length" in text
    assert "source: https://example.org/editing/beats" in text
    assert "lessons rollback beats-per-second" not in text
    assert done.report_path is not None
    assert done.report_path.read_text(encoding="utf-8") == text
    assert ".git" in done.report_path.parts  # never in the checkout's tree


def test_task_carries_knowledge_primitives_and_past_lessons(repo: Path) -> None:
    learn.learn_web(Recorded(), repo, apply=apply)
    asker = Recorded({"candidates": [], "notes": "Nothing worth a change."})
    done = learn.learn_web(asker, repo, topic="hooks", apply=apply)
    [(job, task)] = asker.asked
    assert job.tools == ("WebSearch", "WebFetch")
    assert "Topic: hooks" in task
    assert "`total_length`(tolerance=" in task and "`avoid`" not in task
    assert "## knowledge/rules/total-length.yaml" in task
    assert "tolerance: 0.05" in task  # the knowledge after the kept lesson
    assert "- tighter-length [kept]" in task and "- beats-per-second [dropped]" in task
    assert "examples/rules/total-length/fail/a-bit-long.json" in task
    assert done.results == [] and "No candidate lessons" in learn.report(done)


def test_rolled_back_lesson_is_listed_as_rolled_back(repo: Path) -> None:
    learn.learn_web(Recorded(), repo, apply=apply)
    assert lessons.rollback("reaction-timing", repo, no_suite).kept
    asker = Recorded({"candidates": [], "notes": ""})
    learn.learn_web(asker, repo, apply=apply)
    assert "- reaction-timing [rolled back]" in asker.asked[0][1]


def test_candidates_over_the_limit_are_refused(repo: Path) -> None:
    done = learn.learn_web(Recorded(), repo, limit=1, apply=apply)
    assert [r.state for r in done.results] == ["kept"] + ["refused"] * 4
    assert "over the limit" in done.results[1].problems[0]


def test_a_repeated_id_is_refused(repo: Path) -> None:
    learn.learn_web(Recorded(), repo, apply=apply)
    done = learn.learn_web(Recorded(), repo, apply=apply)
    assert done.results[0].state == "refused"
    assert "applied before" in done.results[0].problems[0]


def test_not_on_main_refuses_before_the_model_runs(repo: Path) -> None:
    _git(repo, "switch", "--quiet", "-c", "other")
    asker = Recorded()
    with pytest.raises(lessons.LessonError, match="on 'main' only"):
        learn.learn_web(asker, repo, apply=apply)
    assert asker.asked == []


def test_prompt_and_schema_load_and_reach_the_runner(tmp_path: Path) -> None:
    seen: list[list[str]] = []

    def runner(args: Any, stdin: str, cwd: Path, timeout: int) -> Run:
        seen.append(list(args))
        body = {"candidates": [], "notes": "none"}
        return Run(0, json.dumps({"subtype": "success", "structured_output": body}))

    claude = Claude(prompts=PROMPTS, runner=runner, cwd=tmp_path)
    answer = claude.ask(learn.JOB, "task")
    assert answer == {"candidates": [], "notes": "none"}
    args = seen[0]
    assert args[args.index("--tools") + 1] == "WebSearch,WebFetch"


def test_cli_learn_web(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(lessons, "default_root", lambda: repo)
    assert main(["learn", "web"], asker=Recorded(), suite=no_suite) == 0
    out = capsys.readouterr().out
    assert "Kept 2, dropped 1, refused 2." in out and "report: " in out
    asker = Recorded({"candidates": [], "notes": ""})
    assert main(["learn", "web", "--json", "--topic", "cuts"], asker=asker, suite=no_suite) == 0
    assert json.loads(capsys.readouterr().out)["topic"] == "cuts"
    _git(repo, "switch", "--quiet", "-c", "other")
    assert main(["learn", "web"], asker=Recorded(), suite=no_suite) == 2
