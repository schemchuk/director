"""Learn from the numbers (T11): stats and findings joined to plans by id; below the sample
no numbers lesson is made and the model is not asked."""

import json
from pathlib import Path
from typing import Any

import pytest
from brain.claude import Claude, Run

from director import learn, lessons, numbers
from director.cli import main

PROMPTS = Path(__file__).parents[1] / "prompts"
STYLES = ["lively-comedy", "action-ad"]
PLAN = "plan-ep-001-lively-comedy-20261204T120000Z"


def no_suite(root: Path) -> list[str]:
    return []


def apply(lesson: lessons.Lesson, root: Path) -> lessons.Outcome:
    return lessons.apply(lesson, root, no_suite)


class Recorded:
    def __init__(self, answer: dict[str, Any]) -> None:
        self.answer = answer
        self.asked: list[tuple[Any, str]] = []

    def ask(self, job: Any, task: str) -> dict[str, Any]:
        self.asked.append((job, task))
        return self.answer


def stats(
    video: str, plan: str | None, contract: str = "stats/v1", curve: bool = True
) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "contract": contract,
        "made_at": "2026-12-05T06:00:00Z",
        "project": "sample-project",
        "video_id": video,
        "episode_id": f"ep-{video}",
        "plan_id": plan,
        "published_at": "2026-12-01T10:00:00Z",
        "period": {"start": "2026-12-01", "end": "2026-12-04"},
        "duration_s": 20,
        "totals": {
            "views": 100,
            "engaged_views": 60,
            "average_view_percentage": 80.0,
            "average_view_duration_s": 16.0,
        },
        "retention": {"status": "not_enough_data"},
        "timeline": [
            {"kind": "beat", "id": "b1", "start_s": 0, "end_s": 4},
            {"kind": "shot", "id": "s1", "start_s": 0, "end_s": 2},
            {"kind": "shot", "id": "s2", "start_s": 2, "end_s": 4},
        ],
    }
    if curve:
        points = [(0.0, 1.0), (0.05, 0.95), (0.15, 0.6), (1.0, 0.5)]
        doc["retention"] = {
            "status": "ok",
            "points": [
                {
                    "elapsedVideoTimeRatio": t,
                    "audienceWatchRatio": w,
                    "relativeRetentionPerformance": 0.5,
                }
                for t, w in points
            ],
        }
    if contract in ("stats/v1.1", "stats/v1.2", "stats/v1.3"):
        doc["totals"]["likes"] = 3
        doc["traffic"] = {"SHORTS": 90}
    if contract in ("stats/v1.2", "stats/v1.3"):
        doc["totals"]["source"] = "analytics"
    if contract == "stats/v1.3":
        doc["format"], doc["totals"]["watch_minutes"] = "long", 120.5
    return doc


def finding(fid: str, video: str, plan: str | None = None) -> dict[str, Any]:
    source = {"project": "sample-project", "video_id": video}
    if plan:
        source["plan_id"] = plan
    return {
        "id": fid,
        "kind": "quality",
        "source": source,
        "moment": {"start_s": 1, "end_s": 3, "start_share": 0.05, "end_share": 0.15},
        "target": {"shot_id": "s2"},
        "numbers": {"metric": "audienceWatchRatio", "value": 0.6, "baseline": 0.95, "videos": 10},
        "hypothesis": "The second shot holds too long before anything moves.",
        "confidence": "medium",
        "rule": "quality.early-drop",
    }


def producer(
    tmp: Path, reels: list[dict[str, Any]], found: list[dict[str, Any]] | None = None
) -> Path:
    """A producer config pointing at a stats folder and a data clone with one findings run."""
    folder, data = tmp / "stats", tmp / "data"
    folder.mkdir()
    (data / "findings").mkdir(parents=True)
    for doc in reels:
        (folder / f"{doc['video_id']}.json").write_text(json.dumps(doc), encoding="utf-8")
    run = {"contract": "findings/v1", "made_at": "2026-12-05T07:00:00Z", "findings": found or []}
    (data / "findings" / "2026-12-05.json").write_text(json.dumps(run), encoding="utf-8")
    config = tmp / "projects.toml"
    config.write_text(
        f'[data]\npath = "{data}"\n\n[[project]]\nname = "sample-project"\nkind = "his"\n'
        f'stats = "{folder}"\n',
        encoding="utf-8",
    )
    return config


def sampled(n: int = numbers.MIN_REELS) -> list[dict[str, Any]]:
    return [stats(f"v{i:02d}", PLAN.replace("001", f"{i:03d}")) for i in range(n)]


@pytest.fixture(autouse=True)
def _styles(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(learn, "styles", lambda root: STYLES)


def test_plan_id_names_the_style() -> None:
    assert numbers.style_of(PLAN, STYLES) == "lively-comedy"
    assert numbers.style_of("plan-a-b-action-ad-20261204T120000Z", STYLES) == "action-ad"
    assert numbers.style_of("plan-ep-001-noir-20261204T120000Z", STYLES) is None
    assert numbers.style_of(None, STYLES) is None


def test_stats_join_to_plans_and_findings_to_reels(tmp_path: Path) -> None:
    reels = [
        stats("a", PLAN),
        stats("b", PLAN, "stats/v1.1"),
        stats("c", None),
        stats("d", PLAN, curve=False),
        stats("e", PLAN, "stats/v1.4"),
        stats("f", PLAN, "stats/v1.2"),
        stats("g", PLAN, "stats/v1.3"),
    ]
    found = [finding("f1", "a"), finding("f2", "c"), finding("f1", "a")]
    got = numbers.read(producer(tmp_path, reels, found), STYLES)
    assert [r.video_id for r in got.reels] == ["a", "b", "c", "d", "f", "g"]
    assert len(got.problems) == 1 and "stats/v1.4" in got.problems[0]
    assert [len(r) for r in got.by_style().values()] == [4]  # with a plan and a curve
    assert [(f.id, f.style) for f in got.findings] == [("f1", "lively-comedy"), ("f2", None)]
    reel = got.reels[0]
    assert reel.watching(0.10) == pytest.approx(0.775)
    assert reel.steepest_drop() == pytest.approx((1.0, 3.0, 0.35))
    assert reel.at(2.0) == ["beat b1", "shot s2"]


def test_below_the_sample_no_numbers_lesson_and_no_model(repo: Path, tmp_path: Path) -> None:
    config = producer(tmp_path, sampled(numbers.MIN_REELS - 1), [finding("f1", "v00")])
    asker = Recorded({"candidates": [], "notes": ""})
    done = learn.learn_numbers(asker, repo, config=config, apply=apply)
    assert asker.asked == [] and done.results == []
    text = learn.report(done)
    assert "Learning from the numbers" in text
    assert "lively-comedy 9 (a numbers lesson needs 10)" in text
    assert "0 usable" in text and "the model was not asked" in text
    assert done.report_path is not None and done.report_path.name.startswith("learn-numbers-")


def lesson(source: str, lesson_id: str = "hold-the-hook") -> dict[str, Any]:
    note = (
        "# Hold the hook\n\nSource: the numbers of the lively style.\n\n"
        "Most viewers leave in the second shot; cut to the action sooner.\n"
    )
    return {
        "id": lesson_id,
        "title": "Cut to the action sooner",
        "source": source,
        "reason": "A third of viewers leave between 1 and 3 s in 10 reels.",
        "changes": [{"path": f"knowledge/craft/{lesson_id}.md", "content": note}],
    }


def test_at_the_sample_the_numbers_reach_the_model(repo: Path, tmp_path: Path) -> None:
    config = producer(tmp_path, sampled(), [finding("f1", "v00"), finding("f2", "zz")])
    answer = {
        "candidates": [
            lesson("finding:f1"),
            lesson("https://example.org/x", "from-the-web"),
            lesson("finding:f2", "unknown-finding"),
        ],
        "notes": "Viewers leave in the second shot.",
    }
    asker = Recorded(answer)
    done = learn.learn_numbers(asker, repo, config=config, apply=apply)
    [(job, task)] = asker.asked
    assert job.name == "learn-numbers" and job.tools == ()
    assert "## Style lively-comedy: 10 reels" in task
    assert "- stats:sample-project/v00 (plan plan-ep-000-lively-comedy-" in task
    assert "steepest drop 1.0-3.0 s (-0.35) during beat b1, shot s2" in task
    assert "- finding:f1 (style lively-comedy" in task and "finding:f2" not in task
    assert "## knowledge/rules/total-length.yaml" in task
    assert [r.state for r in done.results] == ["kept", "refused", "refused"]
    assert "reel or finding it was given" in done.results[1].problems[0]
    assert lessons.history(repo)[0]["source"] == "finding:f1"
    again = Recorded({"candidates": [], "notes": ""})
    learn.learn_numbers(again, repo, config=config, apply=apply)
    assert "- finding:f1 (style" not in again.asked[0][1]  # learned from before


def test_prompt_and_schema_load_with_no_tools(tmp_path: Path) -> None:
    seen: list[list[str]] = []

    def runner(args: Any, stdin: str, cwd: Path, timeout: int) -> Run:
        seen.append(list(args))
        body = {"candidates": [], "notes": "none"}
        return Run(0, json.dumps({"subtype": "success", "structured_output": body}))

    claude = Claude(prompts=PROMPTS, runner=runner, cwd=tmp_path)
    assert claude.ask(learn.NUMBERS_JOB, "task") == {"candidates": [], "notes": "none"}
    assert "WebSearch" not in " ".join(seen[0])


def test_cli_learn_numbers(
    repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(lessons, "default_root", lambda: repo)
    config = producer(tmp_path, sampled(3))
    asker = Recorded({"candidates": [], "notes": ""})
    assert main(["learn", "numbers", "--summary", "--producer", str(config)], asker=asker) == 0
    assert "lively-comedy 3" in capsys.readouterr().out and asker.asked == []
    assert main(["learn", "numbers", "--json", "--producer", str(config)], asker=asker) == 0
    assert json.loads(capsys.readouterr().out)["kind"] == "numbers"
    missing = str(tmp_path / "none.toml")
    assert main(["learn", "numbers", "--producer", missing], asker=asker) == 2
