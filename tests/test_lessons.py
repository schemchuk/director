"""Lessons (T09, ADR 006): apply, keep or drop, list, roll back (AC7)."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from director import check, knowledge, lessons
from director.cli import main

ROOT = Path(__file__).parent / "fixtures" / "lessons"
RULE = "knowledge/rules/total-length.yaml"


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def no_suite(root: Path) -> list[str]:
    return []


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of the knowledge and examples in a git checkout on `main`, pushed to a bare
    remote (`origin`)."""
    for key, value in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"),
    }.items():
        monkeypatch.setenv(key, value)
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "--quiet", "--bare", "--initial-branch=main", str(remote))
    root = tmp_path / "work"
    root.mkdir()
    for name in lessons.ROOTS:
        shutil.copytree(ROOT / name, root / name)
    _git(root, "init", "--quiet", "--initial-branch=main")
    _git(root, "add", ".")
    _git(root, "commit", "--quiet", "-m", "start")
    _git(root, "remote", "add", "origin", str(remote))
    _git(root, "push", "--quiet", "-u", "origin", "main")
    return root


def example(name: str) -> str:
    return (ROOT / "examples/rules/total-length" / name).read_text(encoding="utf-8")


def tighter(lesson_id: str = "tighter-length", tolerance: float = 0.05) -> dict[str, Any]:
    """Tighten `total-length`; its old examples still hold, a new fail example shows it."""
    rule = yaml.safe_load((ROOT / RULE).read_text(encoding="utf-8"))
    rule["params"]["tolerance"] = tolerance
    plan = json.loads(example("pass/sample.json"))
    plan["plan"]["shots"][-1]["length_s"] += 0.9  # 12.9 s for 12: over 5%, under 10%
    plan["plan"]["length_s"] += 0.9
    return {
        "id": lesson_id,
        "title": "A plan keeps closer to its length",
        "source": "https://example.org/length",
        "reason": "Feeds cut a reel that runs long.",
        "changes": [
            {"path": RULE, "content": yaml.safe_dump(rule, sort_keys=False)},
            {
                "path": "examples/rules/total-length/pass/sample-2.json",
                "content": example("pass/sample.json"),
            },
            {
                "path": "examples/rules/total-length/fail/a-bit-long.json",
                "content": json.dumps(plan),
            },
        ],
    }


def verdict(root: Path, plan: dict[str, Any]) -> bool:
    """True when the plan passes the rule as it stands in the checkout."""
    rule = knowledge.load_rule(root / RULE)
    return not check.run(plan["plan"], plan.get("script") or knowledge.sample_script(), [rule])


def test_copied_knowledge_verifies(repo: Path) -> None:
    assert lessons.verify(repo) == []


def test_good_lesson_is_kept_as_one_pushed_commit(repo: Path) -> None:
    before = _git(repo, "rev-parse", "HEAD")
    outcome = lessons.apply(lessons.parse(tighter()), repo, no_suite)
    assert outcome.kept and outcome.warning is None, outcome.problems
    assert _git(repo, "rev-list", "--count", f"{before}..HEAD") == "1"
    assert _git(repo, "rev-parse", "origin/main") == outcome.commit
    assert _git(repo, "status", "--porcelain") == ""
    [entry] = lessons.history(repo)
    assert entry["id"] == "tighter-length" and entry["state"] == "kept"
    assert entry["source"] == "https://example.org/length"
    assert entry["rollback"] == "director lessons rollback tighter-length"


def test_lesson_that_breaks_an_old_example_is_dropped(repo: Path) -> None:
    """Loosened so far that the old `runs-long` fail example (16 s for 12) passes."""
    doc = tighter("too-loose", tolerance=0.5)
    doc["changes"][2]["content"] = example("fail/gap.json")
    before = _git(repo, "rev-parse", "HEAD")
    outcome = lessons.apply(lessons.parse(doc), repo, no_suite)
    assert not outcome.kept
    assert outcome.problems == [
        "examples/rules/total-length/fail/runs-long.json: should fail, passes"
    ]
    assert _git(repo, "rev-parse", "HEAD") == before
    assert _git(repo, "status", "--porcelain") == ""
    [logged] = lessons.dropped(repo)
    assert logged["id"] == "too-loose" and logged["problems"] == outcome.problems


def test_failing_suite_drops_the_lesson(repo: Path) -> None:
    outcome = lessons.apply(lessons.parse(tighter()), repo, lambda root: ["test_x failed"])
    assert not outcome.kept and outcome.problems == ["test_x failed"]
    assert lessons.history(repo) == []
    assert (repo / RULE).read_text(encoding="utf-8") == (ROOT / RULE).read_text(encoding="utf-8")


def test_rollback_restores_the_previous_verdict(repo: Path) -> None:
    """AC7: a kept lesson rolled back by one command, the next plan judged as before."""
    doc = tighter()
    plan = json.loads(doc["changes"][2]["content"])
    assert verdict(repo, plan)
    assert lessons.apply(lessons.parse(doc), repo, no_suite).kept
    assert not verdict(repo, plan)
    outcome = lessons.rollback("tighter-length", repo, no_suite)
    assert outcome.kept and outcome.warning is None
    assert verdict(repo, plan)
    assert _git(repo, "rev-parse", "origin/main") == outcome.commit
    assert [e["state"] for e in lessons.history(repo)] == ["rolled back"]
    with pytest.raises(lessons.LessonError, match="already rolled back"):
        lessons.rollback("tighter-length", repo, no_suite)
    with pytest.raises(lessons.LessonError, match="applied before"):
        lessons.apply(lessons.parse(doc), repo, no_suite)


def test_rollback_with_a_later_lesson_on_the_same_file_is_refused(repo: Path) -> None:
    assert lessons.apply(lessons.parse(tighter("first", 0.06)), repo, no_suite).kept
    later = tighter("second", 0.05)
    later["changes"][1]["path"] = "examples/rules/total-length/pass/sample-3.json"
    later["changes"][2]["path"] = "examples/rules/total-length/fail/a-bit-long-2.json"
    assert lessons.apply(lessons.parse(later), repo, no_suite).kept
    with pytest.raises(lessons.LessonError, match="does not revert cleanly"):
        lessons.rollback("first", repo, no_suite)
    assert _git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    "path",
    [
        "src/director/check.py",
        "../outside/x.yaml",
        "/etc/x.yaml",
        "knowledge/rules/../../src/a.yaml",
        "tests/test_x.json",
        ".github/workflows/ci.yml",
    ],
)
def test_lesson_touching_code_is_refused(path: str) -> None:
    doc = tighter()
    doc["changes"].append({"path": path, "content": "x"})
    with pytest.raises(lessons.LessonError, match="knowledge only|not a knowledge"):
        lessons.parse(doc)


def test_symlink_out_of_knowledge_is_refused(repo: Path) -> None:
    (repo / "knowledge/craft/away").symlink_to(repo.parent)
    doc = tighter()
    doc["changes"].append({"path": "knowledge/craft/away/x.md", "content": "x"})
    _git(repo, "add", ".")
    _git(repo, "commit", "--quiet", "-m", "link")
    with pytest.raises(lessons.LessonError, match="outside its folder"):
        lessons.apply(lessons.parse(doc), repo, no_suite)
    assert not (repo.parent / "x.md").exists()


def test_rule_without_its_own_examples_is_refused() -> None:
    doc = tighter()
    doc["changes"] = doc["changes"][:2]
    with pytest.raises(lessons.LessonError, match="needs a fail example"):
        lessons.parse(doc)


@pytest.mark.parametrize(
    "change, message",
    [
        ({"id": "No"}, "`id`"),
        ({"title": ""}, "`title`"),
        ({"changes": []}, "`changes`"),
        ({"extra": 1}, "unknown field"),
    ],
)
def test_bad_lesson_file_is_refused(change: dict[str, Any], message: str) -> None:
    with pytest.raises(lessons.LessonError, match=message):
        lessons.parse(tighter() | change)


def test_lesson_needs_a_clean_main(repo: Path) -> None:
    (repo / "knowledge/craft/hooks.md").write_text("changed\n", encoding="utf-8")
    with pytest.raises(lessons.LessonError, match="changes of its own"):
        lessons.apply(lessons.parse(tighter()), repo, no_suite)
    _git(repo, "checkout", "--quiet", "--", ".")
    _git(repo, "switch", "--quiet", "-c", "feat/x")
    with pytest.raises(lessons.LessonError, match="on 'main' only"):
        lessons.apply(lessons.parse(tighter()), repo, no_suite)


def test_cli_apply_list_rollback(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(lessons, "default_root", lambda: repo)
    file = tmp_path / "lesson.yaml"
    file.write_text(yaml.safe_dump(tighter()), encoding="utf-8")
    assert main(["lessons", "apply", str(file)], suite=no_suite) == 0
    assert "tighter-length: kept" in capsys.readouterr().out
    assert main(["lessons", "list"]) == 0
    assert "tighter-length [kept]" in capsys.readouterr().out
    assert main(["lessons", "rollback", "tighter-length", "--json"], suite=no_suite) == 0
    assert json.loads(capsys.readouterr().out)["kept"] is True
    assert main(["lessons", "rollback", "nope"], suite=no_suite) == 2
    bad = tighter("bad-one")
    bad["changes"].append({"path": "src/x.yaml", "content": "x"})
    file.write_text(yaml.safe_dump(bad), encoding="utf-8")
    assert main(["lessons", "apply", str(file)], suite=no_suite) == 2
    assert "never code" in capsys.readouterr().err
