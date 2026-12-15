"""Its own work (T22): every direct logged, the week's first-answer failures a source of
lessons, the pass rate kept before and after a lesson."""

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from brain.claude import Claude, Run

from director import learn, work
from director.cli import main
from test_direct import BAD, GOOD, SAMPLES, Fake
from test_learn import Recorded, apply

PROMPTS = Path(__file__).parents[1] / "prompts"


def _lines() -> list[dict[str, Any]]:
    text = work.log_path().read_text(encoding="utf-8")
    return [json.loads(x) for x in text.splitlines()]


def test_every_direct_logs_a_line_and_keeps_its_plan(tmp_path: Path) -> None:
    script = SAMPLES / "script.v1.json"
    assert main(["direct", str(script), "--avoid", "move:orbit"], asker=Fake(GOOD)) == 0
    assert main(["direct", str(script)], asker=Fake(BAD, BAD, GOOD)) == 0
    assert main(["direct", str(script)], asker=Fake(BAD, BAD, BAD)) == 1
    first, third, failed = _lines()
    assert [e["answers"] for e in (first, third, failed)] == [1, 3, 3]
    assert [e["passed"] for e in (first, third, failed)] == [True, True, False]
    assert first["failed"] == [[]] and first["flags"] == {"avoid": ["move:orbit"]}
    assert third["failed"][0] and third["failed"][1] and third["failed"][2] == []
    assert all(failed["failed"]) and failed["problems"]
    assert first["style"] == "lively-comedy" and first["script_id"] == "sample-001"
    assert first["consumer"] == str(Path.cwd()) and first["script"] == str(script.resolve())
    assert (work.plans_dir() / f"{first['plan_id']}.json").is_file()


def test_plans_older_than_30_days_go() -> None:
    old = work.plans_dir() / "plan-old.json"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text("{}", encoding="utf-8")
    month = (datetime.now(UTC) - timedelta(days=31)).timestamp()
    os.utime(old, (month, month))
    work.prune(datetime.now(UTC))
    assert not old.exists()


def _log(entries: list[dict[str, Any]]) -> None:
    path = work.log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        log.write("not json\n")  # a broken line is skipped
        for e in entries:
            log.write(json.dumps(e) + "\n")


def _entry(n: int, at: datetime, first: list[str], style: str = "lively-comedy") -> dict[str, Any]:
    return {
        "at": at.isoformat(timespec="seconds"),
        "plan_id": f"plan-s{n}-{style}",
        "style": style,
        "answers": 2 if first else 1,
        "failed": [first, []] if first else [[]],
        "problems": [f"{r}: too long" for r in first],
        "passed": True,
    }


NOW = datetime.now(UTC)


def _week(now: datetime = NOW) -> None:
    _log(
        [
            _entry(1, now - timedelta(days=1), ["line-fits", "cut-rhythm"]),
            _entry(2, now - timedelta(days=2), ["line-fits"]),
            _entry(3, now - timedelta(days=3), ["line-fits", "cut-rhythm"]),
            _entry(4, now - timedelta(days=4), []),
            _entry(5, now - timedelta(days=5), [], "action-ad"),
            _entry(6, now - timedelta(days=9), ["cut-rhythm"]),  # out of the week
        ]
    )


def test_a_rule_failed_first_in_3_of_7_days_is_a_candidate() -> None:
    _week()
    entries = work.week(NOW)
    assert len(entries) == 5
    found = work.candidates(entries)
    assert found == {"line-fits": ["plan-s1-lively-comedy", "plan-s2-lively-comedy",
                                   "plan-s3-lively-comedy"]}  # fmt: skip
    assert work.first_pass(entries) == (2, 5)
    text = work.summary(entries, NOW)
    assert "## Rule `line-fits`: failed the first answer in 3 plans" in text
    assert "work:plan-s2-lively-comedy" in text and "cut-rhythm` " not in text


LESSON = {
    "id": "meet-line-fits",
    "title": "Give a line shot room for its line",
    "source": "work:plan-s2-lively-comedy",
    "reason": "Three plans failed line-fits on the first answer.",
    "changes": [
        {
            "path": "knowledge/craft/line-room.md",
            "content": "# Line room\n\nSource: work:plan-s2-lively-comedy (own work).\n\n"
            "A shot with a line runs as long as the line, a pause and a tail.\n",
        }
    ],
}


def test_learn_work_keeps_a_lesson_from_a_given_plan_only(repo: Path) -> None:
    _week()
    stranger = LESSON | {"id": "stranger", "source": "work:plan-unknown"}
    asker = Recorded({"candidates": [LESSON, stranger], "notes": "line-fits fails first"})
    done = learn.learn_work(asker, repo, apply=apply, now=lambda: NOW)
    assert {r.id: r.state for r in done.results} == {
        "meet-line-fits": "kept",
        "stranger": "refused",
    }
    refused = [r for r in done.results if r.id == "stranger"][0]
    assert "work:<a plan id it was given>" in refused.problems[0]
    job, task = asker.asked[0]
    assert job.name == "learn-work" and job.tools == ()
    assert "Rule `line-fits`" in task
    assert done.rates[0] == "action-ad: yesterday —, 7 days 1/1"
    assert done.rates[1].startswith("lively-comedy: yesterday ") and done.rates[1].endswith(
        ", 7 days 1/4"
    )
    store = work.load_store(repo / ".git")
    assert store["lessons"]["meet-line-fits"]["before"] == [2, 5]
    assert "meet-line-fits: before 2/5, after 7 days waits until" in learn.report(done)
    later = work.remember(repo / ".git", NOW + timedelta(days=8), [], [])
    assert later["lessons"]["meet-line-fits"]["after"] == [0, 0]
    assert work.lesson_lines(later) == ["meet-line-fits: before 2/5, after 7 days —"]


def test_no_rule_over_the_threshold_asks_no_model(repo: Path) -> None:
    _log([_entry(1, NOW - timedelta(days=1), ["line-fits"])])
    asker = Recorded({"candidates": [LESSON], "notes": ""})
    done = learn.learn_work(asker, repo, apply=apply, now=lambda: NOW)
    assert asker.asked == [] and done.results == []
    assert "the model was not asked" in done.notes
    assert "Work: 1 plan(s) in 7 days, 0 passed on the first answer" in learn.report(done)


def test_rates_split_yesterday_from_the_week() -> None:
    now = datetime(2026, 12, 16, 9, 15).astimezone()
    yesterday = now - timedelta(days=1)
    entries = [
        _entry(1, yesterday, []),
        _entry(2, yesterday, ["line-fits"]),
        _entry(3, now - timedelta(days=3), []),
    ]
    assert work.rates(entries, now) == {
        "lively-comedy": {"yesterday": [1, 2], "week": [2, 3]},
    }
    assert work.rate_lines(work.rates(entries, now)) == ["lively-comedy: yesterday 1/2, 7 days 2/3"]


def test_cli_learn_work_summary(capsys: pytest.CaptureFixture[str]) -> None:
    _week()
    assert main(["learn", "work", "--summary"]) == 0
    assert "5 plan(s) in 7 days, 2 passed on the first answer." in capsys.readouterr().out


def test_prompt_and_schema_reach_the_runner(tmp_path: Path) -> None:
    seen: list[tuple[list[str], str]] = []

    def runner(args: Any, stdin: str, cwd: Path, timeout: int) -> Run:
        seen.append((list(args), stdin))
        body = {"candidates": [], "notes": "x"}
        return Run(0, json.dumps({"subtype": "success", "structured_output": body}))

    answer = Claude(prompts=PROMPTS, runner=runner, cwd=tmp_path).ask(learn.WORK_JOB, "task")
    assert answer == {"candidates": [], "notes": "x"}
    args, stdin = seen[0]
    assert "--tools" not in args or args[args.index("--tools") + 1] == ""
    assert '"^work:' in args[args.index("--json-schema") + 1]
    assert "Do not loosen a rule" in stdin


def test_monday_message_carries_the_first_answer_rates(repo: Path, tmp_path: Path) -> None:
    from director import weekly
    from test_numbers import producer, sampled
    from test_weekly import ByJob, _day

    monday = _day(0)
    _week(monday)
    answers: dict[str, dict[str, Any]] = {
        "learn-work": {"candidates": [LESSON], "notes": ""},
        "learn-web": {"candidates": [], "notes": ""},
    }
    config = producer(tmp_path, sampled(1))
    week = weekly.run(ByJob(answers), repo, config=config, apply=apply, now=lambda: monday)
    assert [r.kind for r in week.rounds] == ["work", "numbers", "web"]
    text = weekly.message(week)
    assert "Перша відповідь проходить (вчора, 7 днів):" in text
    assert "meet-line-fits: до уроку " in text and "чекає до" in text
