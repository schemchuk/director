"""Lessons (T09, ADR 006): a change to the director's knowledge, kept only if every test passes.

A lesson is a YAML (or JSON) file:

    id: hook-under-two-seconds          # lower case, digits, dashes; new for every lesson
    title: The hook lands in the first two seconds
    source: https://example.org/article # a URL, or where in the numbers it came from
    reason: why this changes the direction
    changes:                            # whole files under knowledge/ or examples/
      - path: knowledge/rules/hook-first.yaml
        content: |
          ...
      - path: examples/rules/old-rule/pass/x.json
        delete: true

`apply` writes the changes into a clean checkout on `main` (the live clone, pulled first),
runs the knowledge check and the test suite, and then keeps the lesson as one commit,
pushed, or drops it: the files go back as they were and the drop is logged. A rule or style
the lesson writes must come with a pass and a fail example of its own (spec F6). `rollback`
reverts a kept lesson's commit under the same tests. Git holds the kept lessons (trailers
`Lesson-Id`, `Lesson-Source`, `Lesson-Rollback`); dropped ones are logged in the git folder.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import textwrap
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from director import check, contracts, knowledge, live, resources, work
from director.check import Doc

ROOTS = ("knowledge", "examples")
SUFFIXES = {".yaml", ".md", ".json"}
ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
SUITE_TIMEOUT = 900  # seconds

Suite = Callable[[Path], list[str]]


def default_root() -> Path:
    """The checkout lessons go into: the one this code runs from (the live clone)."""
    return resources.repo_dir()


class LessonError(Exception):
    """The lesson is refused before anything is written: bad file, path or checkout state."""


@dataclass(frozen=True)
class Change:
    path: str
    content: str | None  # None: delete the file


@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    source: str
    reason: str
    changes: list[Change]


@dataclass
class Outcome:
    """What `apply` or `rollback` did: kept (with the commit) or dropped (with why)."""

    id: str
    kept: bool
    commit: str | None = None
    problems: list[str] = field(default_factory=list)
    warning: str | None = None


def _text(source: str, doc: dict[str, Any], key: str) -> str:
    value = doc.get(key)
    if not isinstance(value, str) or not value.strip():
        raise LessonError(f"{source}: a lesson needs `{key}`")
    return " ".join(value.split())


def _path(source: str, given: Any) -> str:
    if not isinstance(given, str) or not given:
        raise LessonError(f"{source}: a change needs a `path`")
    path = PurePosixPath(given)
    if path.is_absolute() or ".." in path.parts or "\\" in given or path.parts[0] not in ROOTS:
        raise LessonError(
            f"{source}: {given!r} is outside {' and '.join(f'{r}/' for r in ROOTS)}; "
            "a lesson changes knowledge only, never code"
        )
    if path.suffix not in SUFFIXES or len(path.parts) < 3:
        raise LessonError(f"{source}: {given!r} is not a knowledge or example file")
    return str(path)


def parse(doc: Any, source: str = "lesson") -> Lesson:
    """A lesson from its loaded YAML or JSON; refuses a bad one with the reason."""
    if not isinstance(doc, dict):
        raise LessonError(f"{source}: a lesson is a mapping")
    extra = set(doc) - {"id", "title", "source", "reason", "changes"}
    if extra:
        raise LessonError(f"{source}: unknown field(s) {', '.join(sorted(extra))}")
    lesson_id = doc.get("id")
    if not isinstance(lesson_id, str) or not ID.match(lesson_id):
        raise LessonError(f"{source}: `id` is 3-64 lower-case letters, digits and dashes")
    given = doc.get("changes")
    if not isinstance(given, list) or not given:
        raise LessonError(f"{source}: a lesson needs a list of `changes`")
    changes, seen = [], set()
    for n, item in enumerate(given):
        where = f"{source}: changes[{n}]"
        if not isinstance(item, dict) or set(item) - {"path", "content", "delete"}:
            raise LessonError(f"{where}: a change has `path` and `content` or `delete: true`")
        path = _path(where, item.get("path"))
        if path in seen:
            raise LessonError(f"{where}: {path} is changed twice")
        seen.add(path)
        if item.get("delete") is True and "content" not in item:
            changes.append(Change(path, None))
        elif isinstance(item.get("content"), str) and "delete" not in item:
            changes.append(Change(path, item["content"]))
        else:
            raise LessonError(f"{where}: give `content` (text) or `delete: true`, not both")
    _needs_examples(source, changes)
    return Lesson(
        lesson_id,
        _text(source, doc, "title"),
        _text(source, doc, "source"),
        _text(source, doc, "reason"),
        changes,
    )


def _needs_examples(source: str, changes: list[Change]) -> None:
    """A rule or style the lesson writes comes with its own pass and fail example."""
    written = {PurePosixPath(c.path) for c in changes if c.content is not None}
    for path in written:
        if path.parts[:2] not in {("knowledge", "rules"), ("knowledge", "styles")}:
            continue
        folder = PurePosixPath("examples", path.parts[1], path.stem)
        for verdict in ("pass", "fail"):
            if not any(p.parent == folder / verdict for p in written):
                raise LessonError(
                    f"{source}: {path} needs a {verdict} example in {folder / verdict}/"
                )


def load(path: Path) -> Lesson:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))  # JSON is YAML too
    except (OSError, yaml.YAMLError) as err:
        raise LessonError(f"{path}: cannot read: {err}") from None
    return parse(doc, str(path))


def verify(root: Path) -> list[str]:
    """The knowledge check of a checkout: every file loads, every rule and style has a pass
    and a fail example, and every example meets its verdict. Problems, one per line."""
    folder, kinds = root / "knowledge", root / "examples"
    try:
        base = knowledge.rules(folder / "rules")
        catalogue = knowledge.styles(folder / "styles", base)
        knowledge.craft(folder / "craft")
    except (knowledge.KnowledgeError, OSError) as err:
        return [str(err)]
    problems = []
    sets = [("rules", r.id, [r]) for r in base]
    sets += [("styles", s.id, s.ruleset(base)) for s in catalogue]
    for kind, name, ruleset in sets:
        try:
            found = knowledge.examples(name, kinds / kind, kind)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
            problems.append(f"examples/{kind}/{name}: cannot read: {err}")
            continue
        if {e.passes for e in found} != {True, False}:
            problems.append(f"examples/{kind}/{name}: needs a pass and a fail example")
        for e in found:
            where = e.path.relative_to(root)
            try:
                contracts.validate(e.script, "script")
                contracts.validate(e.plan, "plan", script=e.script)
            except contracts.ContractError as err:
                problems.append(f"{where}: invalid: {'; '.join(err.problems)}")
                continue
            failures = check.run(e.plan, e.script, ruleset)
            if e.passes and failures:
                problems.append(f"{where}: should pass, fails: {failures[0]}")
            elif not e.passes and not failures:
                problems.append(f"{where}: should fail, passes")
    return problems


def pytest_suite(root: Path) -> list[str]:
    """The project's whole test suite in `root`; its last lines when it fails."""
    try:
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=SUITE_TIMEOUT,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return [f"the test suite gave no answer in {SUITE_TIMEOUT} s"]
    if done.returncode == 0:
        return []
    tail = (done.stdout + done.stderr).strip().splitlines()[-5:]
    return ["the test suite failed:", *tail]


def ready(root: Path, what: str = "lessons") -> str | None:
    """Refuse unless `root` is a clean checkout on `main`; pull it when it has `origin`.
    Returns the remote's name, or None for a checkout without one."""
    try:
        if live.branch(root) != live.MAIN:
            raise LessonError(f"{what} go on {live.MAIN!r} only; {root} is on another branch")
        if live.git(root, "status", "--porcelain"):
            raise LessonError(f"{root} has changes of its own; commit or stash them first")
        if "origin" not in live.git(root, "remote").split():
            return None
        live.pull(root)
    except live.LiveError as err:
        raise LessonError(str(err)) from None
    return "origin"


def _restore(root: Path) -> None:
    """Put knowledge/ and examples/ back as committed (the checkout was clean before)."""
    live.git(root, "checkout", "HEAD", "--", *ROOTS)
    live.git(root, "clean", "-fdq", "--", *ROOTS)


def push(root: Path, remote: str | None) -> str | None:
    if remote is None:
        return "not pushed: the checkout has no `origin`"
    try:
        live.git(root, "push", "--quiet", remote, live.MAIN)
    except live.LiveError as err:
        return f"kept but not pushed ({err}); the next lesson's pull and push carry it"
    return None


def _drop_log(root: Path) -> Path:
    return Path(live.git(root, "rev-parse", "--absolute-git-dir")) / "director" / "dropped.jsonl"


def _log_drop(root: Path, lesson: Lesson, problems: list[str]) -> None:
    path = _drop_log(root)
    path.parent.mkdir(exist_ok=True)
    entry = {
        "id": lesson.id,
        "title": lesson.title,
        "source": lesson.source,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "problems": problems,
    }
    with path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _tests(root: Path, suite: Suite) -> list[str]:
    return verify(root) or suite(root)


def commit_message(subject: str, body: str, trailers: dict[str, str]) -> str:
    lines = textwrap.fill(body, 72)
    return f"{subject}\n\n{lines}\n\n" + "".join(f"{k}: {v}\n" for k, v in trailers.items())


CHECKED = ("knowledge/rules/", "knowledge/styles/")
MOST_BROKEN = 1  # of the week's real plans a new rule may fail (T23)
Stored = Sequence[tuple[str, Doc, Doc]]  # (plan id, plan, script)


def _verdicts(root: Path, plans: Stored) -> dict[str, set[str]]:
    """The rules each stored plan fails under the knowledge in `root` now, by plan id."""
    folder = root / "knowledge"
    base = knowledge.rules(folder / "rules")
    styles = {s.id: s for s in knowledge.styles(folder / "styles", base)}
    out = {}
    for plan_id, plan, script in plans:
        style = styles.get(str(plan.get("style")))
        rules = style.ruleset(base) if style else [r for r in base if not r.opt_in]
        out[plan_id] = {f.rule for f in check.run(plan, script, rules)}
    return out


def broken(before: dict[str, set[str]], root: Path, plans: Stored) -> list[str]:
    """The stored plans that fail a rule now that they did not fail before the lesson."""
    after = _verdicts(root, plans)
    return [pid for pid, rules in after.items() if rules - before.get(pid, set())]


def apply(
    lesson: Lesson,
    root: Path | None = None,
    suite: Suite = pytest_suite,
    plans: Stored | None = None,
) -> Outcome:
    """Apply one lesson: kept as one pushed commit if every test passes, else dropped.
    A lesson that changes a rule or a style is also run on the week's real plans (`plans`,
    default the work log's copies): it is dropped when it fails more than `MOST_BROKEN`."""
    root = root or default_root()
    remote = ready(root)
    if lesson.id in {e["id"] for e in history(root)}:
        raise LessonError(f"lesson {lesson.id!r} was applied before; give a new id")
    for change in lesson.changes:
        target = root / change.path
        if not target.resolve().is_relative_to(root.resolve() / change.path.split("/")[0]):
            raise LessonError(f"{change.path} leads outside its folder")
        if change.content is None and not target.is_file():
            raise LessonError(f"{change.path} does not exist, it cannot be deleted")
    checks = any(c.path.startswith(CHECKED) for c in lesson.changes)
    if checks and plans is None:
        plans = work.stored(datetime.now(UTC))
    before = _verdicts(root, plans) if checks and plans else {}
    try:
        for change in lesson.changes:
            target = root / change.path
            if change.content is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(change.content, encoding="utf-8")
        if not live.git(root, "status", "--porcelain"):
            raise LessonError(f"lesson {lesson.id!r} changes nothing")
        problems = _tests(root, suite)
        if not problems and checks and plans:
            ids = broken(before, root, plans)
            if len(ids) > MOST_BROKEN:
                problems = [
                    f"it fails {len(ids)} of the {len(plans)} real plans of the last "
                    f"{work.DAYS} days (at most {MOST_BROKEN}): {', '.join(ids)}"
                ]
        if problems:
            _restore(root)
            _log_drop(root, lesson, problems)
            return Outcome(lesson.id, kept=False, problems=problems)
        live.git(root, "add", "--", *ROOTS)
        trailers = {"Lesson-Id": lesson.id, "Lesson-Source": lesson.source}
        message = commit_message(f"feat(lesson): {lesson.title}", lesson.reason, trailers)
        live.git(root, "commit", "--quiet", "-m", message)
    except BaseException:
        if live.git(root, "status", "--porcelain"):
            _restore(root)
        raise
    commit = live.git(root, "rev-parse", "HEAD")
    return Outcome(lesson.id, kept=True, commit=commit, warning=push(root, remote))


def rollback(lesson_id: str, root: Path | None = None, suite: Suite = pytest_suite) -> Outcome:
    """Revert a kept lesson's commit, under the same tests; refused on a conflict."""
    root = root or default_root()
    remote = ready(root)
    found = [e for e in history(root) if e["id"] == lesson_id]
    if not found:
        raise LessonError(f"no kept lesson {lesson_id!r} (see `director lessons list`)")
    if found[0]["state"] != "kept":
        raise LessonError(f"lesson {lesson_id!r} is already rolled back")
    try:
        live.git(root, "revert", "--no-commit", found[0]["commit"])
    except live.LiveError as err:
        live.git(root, "revert", "--abort")
        raise LessonError(
            f"lesson {lesson_id!r} does not revert cleanly ({err}); roll back the later "
            "lessons that change the same files first"
        ) from None
    problems = _tests(root, suite)
    if problems:
        live.git(root, "revert", "--abort")
        return Outcome(lesson_id, kept=False, problems=problems)
    message = commit_message(
        f"revert(lesson): {found[0]['title']}",
        f"Roll back lesson {lesson_id} ({found[0]['commit'][:7]}).",
        {"Lesson-Rollback": lesson_id},
    )
    live.git(root, "commit", "--quiet", "-m", message)
    commit = live.git(root, "rev-parse", "HEAD")
    return Outcome(lesson_id, kept=True, commit=commit, warning=push(root, remote))


_FIELDS = (
    "%H",
    "%cI",
    "%s",
    *(
        f"%(trailers:key={k},valueonly,separator=)"
        for k in ("Lesson-Id", "Lesson-Source", "Lesson-Rollback")
    ),
)


def history(root: Path | None = None) -> list[dict[str, Any]]:
    """Every lesson applied in this checkout, newest first, kept or rolled back."""
    root = root or default_root()
    out = live.git(root, "log", "--format=" + "%x1f".join(_FIELDS) + "%x1e")
    lessons: list[dict[str, Any]] = []
    rolled: dict[str, str] = {}  # lesson id: when it was rolled back
    for record in out.split("\x1e"):
        parts = [p.strip() for p in record.split("\x1f")]
        if len(parts) != len(_FIELDS):
            continue
        commit, date, subject, lesson_id, source, rollback_of = parts
        if rollback_of:
            rolled.setdefault(rollback_of, date)
        elif lesson_id:
            lessons.append(
                {
                    "id": lesson_id,
                    "title": subject.removeprefix("feat(lesson): "),
                    "source": source,
                    "commit": commit,
                    "date": date,
                }
            )
    for entry in lessons:
        entry["state"] = "rolled back" if entry["id"] in rolled else "kept"
        entry["rolled_back"] = rolled.get(entry["id"])
        entry["rollback"] = f"director lessons rollback {entry['id']}"
    return lessons


def dropped(root: Path | None = None) -> list[dict[str, Any]]:
    """Dropped lessons logged in this checkout, newest first."""
    path = _drop_log(root or default_root())
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in reversed(lines) if line.strip()]


def as_dict(outcome: Outcome) -> dict[str, Any]:
    return asdict(outcome)
