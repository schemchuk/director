"""T23: a rule that fails the week's real plans is dropped with their ids; a check no
primitive has goes to `knowledge/wanted-checks.yaml` once and is counted on a repeat."""

import json
import subprocess
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

from director import learn, lessons, wanted, weekly, work
from director.resources import data_dir
from test_learn import ANSWER, Recorded, apply

ROOT = Path(__file__).parents[1]
SAMPLE = json.loads((data_dir("schema") / "samples" / "script.v1.json").read_text("utf-8"))
NOW = datetime.now(UTC)


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _tighter() -> dict[str, Any]:
    """The recorded lesson that cuts `total-length`'s tolerance from 10 % to 5 %."""
    found: dict[str, Any] = json.loads(ANSWER.read_text("utf-8"))["candidates"][0]
    assert found["id"] == "tighter-length"
    return found


def _store(repo: Path, long_ones: int) -> list[str]:
    """The week's real plans in the work log: `long_ones` run 7.5 % long (they pass at 10 %
    and fail at 5 %), two more run right. Their plan ids."""
    fixture = repo / "examples/rules/total-length/pass/sample.json"
    good = json.loads(fixture.read_text("utf-8"))["plan"]
    ids = []
    for n in range(long_ones + 2):
        plan = json.loads(json.dumps(good))
        plan["id"] = f"plan-real-{n}"
        if n < long_ones:
            last = plan["shots"][-1]
            last["length_s"] = round(last["length_s"] + 0.075 * plan["length_s"], 3)
            plan["length_s"] = round(last["start_s"] + last["length_s"], 3)
        entry = {"at": (NOW - timedelta(days=1)).isoformat(), "plan_id": plan["id"]}
        work.plans_dir().mkdir(parents=True, exist_ok=True)
        (work.plans_dir() / f"{plan['id']}.json").write_text(json.dumps(plan), "utf-8")
        (work.plans_dir() / f"{plan['id']}.script.json").write_text(json.dumps(SAMPLE), "utf-8")
        with work.log_path().open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
        ids.append(plan["id"])
    return ids


def test_a_rule_failing_2_of_the_weeks_plans_is_dropped_with_their_ids(repo: Path) -> None:
    ids = _store(repo, long_ones=2)
    done = learn.learn_web(Recorded({"candidates": [_tighter()], "notes": ""}), repo, apply=apply)
    [result] = done.results
    assert result.state == "dropped"
    assert (
        f"fails 2 of the 4 real plans of the last 7 days (at most 1): {ids[0]}, {ids[1]}"
        in (result.problems[0])
    )
    assert "tolerance: 0.1" in (repo / "knowledge/rules/total-length.yaml").read_text("utf-8")
    assert lessons.dropped(repo)[0]["id"] == "tighter-length"


def test_a_rule_failing_1_of_the_weeks_plans_is_kept(repo: Path) -> None:
    _store(repo, long_ones=1)
    done = learn.learn_web(Recorded({"candidates": [_tighter()], "notes": ""}), repo, apply=apply)
    assert [r.state for r in done.results] == ["kept"]


def test_a_craft_note_is_not_run_on_the_plans(repo: Path) -> None:
    _store(repo, long_ones=3)
    note = json.loads(ANSWER.read_text("utf-8"))["candidates"][1]
    done = learn.learn_web(Recorded({"candidates": [note], "notes": ""}), repo, apply=apply)
    assert [r.state for r in done.results] == ["kept"]


NEED = {
    "id": "product-early",
    "checks": "a shot that shows the product starts within the first N seconds",
    "source": "https://example.org/ads",
}


def test_a_wanted_check_is_added_once_and_counted_on_a_repeat(repo: Path) -> None:
    answer = {"candidates": [], "notes": "", "wanted_checks": [NEED, NEED | {"id": "Bad id"}]}
    done = learn.learn_web(Recorded(answer), repo, apply=apply)
    assert done.wanted_new == ["product-early"] and done.wanted_again == []
    assert "Wanted checks (knowledge/wanted-checks.yaml): new product-early" in learn.report(done)
    [found] = wanted.load(repo)
    assert found.times == 1 and found.first_asked == NOW.date()
    assert _git(repo, "log", "-1", "--format=%s").startswith("chore(knowledge): wanted checks")
    assert _git(repo, "rev-parse", "origin/main") == _git(repo, "rev-parse", "HEAD")
    assert _git(repo, "status", "--porcelain") == ""
    again = {"candidates": [], "notes": "", "wanted_checks": [NEED, NEED]}
    done = learn.learn_web(Recorded(again), repo, apply=apply)
    assert done.wanted_new == [] and done.wanted_again == ["product-early"]
    [found] = wanted.load(repo)
    assert found.times == 2 and found.first_asked == NOW.date()
    task = learn.task(repo)
    assert "## knowledge/wanted-checks.yaml" in task  # the next round sees what is wanted


def test_monday_names_the_new_wanted_checks(repo: Path, tmp_path: Path) -> None:
    from test_numbers import producer, sampled
    from test_weekly import ByJob, _day

    answer = {"candidates": [], "notes": "", "wanted_checks": [NEED]}
    monday = _day(0)
    config = producer(tmp_path, sampled(1))
    week = weekly.run(ByJob({"learn-web": answer}), repo, config=config, apply=apply,
                      now=lambda: monday)  # fmt: skip
    text = weekly.message(week)
    assert "Нові перевірки, яких бракує (knowledge/wanted-checks.yaml):" in text
    assert "product-early: a shot that shows the product" in text


def test_the_file_holds_the_needs_already_named() -> None:
    found = {w.id: w for w in wanted.load(ROOT)}
    assert {"product-early", "closing-hold", "name-with-picture"} <= set(found)
    # T24 made these two primitives; their rules are kept, so they leave the file.
    assert not {"loop-first-last-alike", "payoff-near-end"} & set(found)
    assert found["product-early"].first_asked == date(2026, 12, 5)
    assert all(w.source.startswith("https://") for w in found.values())
    text = (ROOT / wanted.PATH).read_text("utf-8")
    assert wanted.dump(list(found.values())) == text  # the file is written as the code writes


@pytest.mark.parametrize(
    ("doc", "why"),
    [
        ({"id": "x"}, "needs exactly"),
        (NEED | {"first_asked": "soon", "times": 1}, "first_asked must be a date"),
        (NEED | {"first_asked": date(2026, 12, 5), "times": 0}, "times must be"),
        (NEED | {"id": "No", "first_asked": date(2026, 12, 5), "times": 1}, "id 'No'"),
    ],
)
def test_the_files_format_is_checked(tmp_path: Path, doc: dict[str, Any], why: str) -> None:
    (tmp_path / "knowledge").mkdir()
    (tmp_path / wanted.PATH).write_text(yaml.safe_dump([doc]), encoding="utf-8")
    with pytest.raises(wanted.WantedError, match=why):
        wanted.load(tmp_path)


def test_a_lesson_cannot_write_the_file() -> None:
    doc = {
        "id": "write-wanted",
        "title": "t",
        "source": "https://example.org/x",
        "reason": "r",
        "changes": [{"path": wanted.PATH, "content": ""}],
    }
    with pytest.raises(lessons.LessonError, match="not a knowledge or example file"):
        lessons.parse(doc)
