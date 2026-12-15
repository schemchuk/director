"""Its own work (T22): every `direct` logged, the week's failures a source of lessons.

Each `direct` (CLI and MCP, through `api.direct_file`) appends one line to
`<state>/work.jsonl` (state: `DIRECTOR_STATE`, default `~/.local/state/director`): time, plan
id, script id, style, the consumer's folder, answers used, the rules failed on each answer,
the call's flags, passed or not. The final plan is copied to `<state>/plans/`, kept 30 days.
A log that cannot be written never fails the direction: it comes back as a warning.

The round `director learn work` (`learn.learn_work`) reads the last 7 days: a rule that
failed the first answer in at least `THRESHOLD` plans is a candidate for a lesson that
teaches the prompt to meet it. The first-answer pass rate a style (yesterday and the 7
days) and each work lesson's rate before it and 7 days after are kept in
`.git/director/work.json` of the checkout lessons go into.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from director import bot
from director.check import Doc
from director.direct import Direction

KEEP_DAYS = 30
DAYS = 7
THRESHOLD = 3
PROBLEMS = 5  # first-answer failure texts kept a line, for the learning job


def log_path() -> Path:
    return bot.state_dir() / "work.jsonl"


def plans_dir() -> Path:
    return bot.state_dir() / "plans"


def _rules(failures: Sequence[Any]) -> list[str]:
    return sorted({f.rule for f in failures})


def record(
    direction: Direction,
    script: Doc,
    flags: dict[str, Any],
    script_path: Path,
    now: datetime | None = None,
) -> str | None:
    """Log one direction and keep its plan; a warning if the log could not be written."""
    at = now or datetime.now(UTC)
    plan = direction.plan
    first = direction.history[0] if direction.history else []
    entry = {
        "at": at.isoformat(timespec="seconds"),
        "plan_id": plan.get("id"),
        "script_id": script.get("id"),
        "style": plan.get("style"),
        "consumer": str(Path.cwd()),
        "script": str(script_path.resolve()),
        "answers": direction.tries,
        "failed": [_rules(fs) for fs in direction.history],
        "problems": [str(f) for f in first[:PROBLEMS]],
        "flags": {k: v for k, v in flags.items() if v},
        "passed": direction.ok,
    }
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        folder = plans_dir()
        folder.mkdir(exist_ok=True)
        text = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
        (folder / f"{entry['plan_id']}.json").write_text(text, encoding="utf-8")
        words = json.dumps(script, ensure_ascii=False, indent=2) + "\n"  # T23 checks it again
        (folder / f"{entry['plan_id']}.script.json").write_text(words, encoding="utf-8")
        prune(at)
    except OSError as err:
        return f"the work log was not written: {err}"
    return None


def prune(now: datetime) -> None:
    """Plans older than `KEEP_DAYS` go."""
    edge = (now - timedelta(days=KEEP_DAYS)).timestamp()
    for path in plans_dir().glob("*.json"):
        if path.stat().st_mtime < edge:
            path.unlink()


def _at(text: str) -> datetime:
    at = datetime.fromisoformat(text)
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def read(since: datetime, until: datetime | None = None) -> list[dict[str, Any]]:
    """The log lines from `since` (to `until`); a broken line is skipped."""
    path = log_path()
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
            at = _at(entry["at"])
        except (ValueError, KeyError, TypeError):
            continue
        if at >= since and (until is None or at < until):
            found.append(entry)
    return found


def week(now: datetime) -> list[dict[str, Any]]:
    return read(now - timedelta(days=DAYS), now)


def stored(now: datetime) -> list[tuple[str, Doc, Doc]]:
    """The week's real plans with their scripts, as kept in `plans/` (T23); one whose copy
    is gone or broken is left out."""
    found = []
    for e in week(now):
        base = plans_dir() / str(e.get("plan_id"))
        try:
            plan = json.loads(base.with_name(base.name + ".json").read_text(encoding="utf-8"))
            script = json.loads(
                base.with_name(base.name + ".script.json").read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            continue
        found.append((str(e["plan_id"]), plan, script))
    return found


def candidates(entries: list[dict[str, Any]], threshold: int = THRESHOLD) -> dict[str, list[str]]:
    """Rules that failed the first answer in at least `threshold` plans: their plan ids."""
    found: dict[str, list[str]] = {}
    for e in entries:
        for rule in (e.get("failed") or [[]])[0]:
            found.setdefault(rule, []).append(str(e["plan_id"]))
    return {r: ids for r, ids in sorted(found.items()) if len(ids) >= threshold}


def first_pass(entries: list[dict[str, Any]]) -> tuple[int, int]:
    """(plans that passed on the first answer, plans)."""
    return sum(e.get("answers") == 1 and bool(e.get("passed")) for e in entries), len(entries)


def rates(entries: list[dict[str, Any]], now: datetime) -> dict[str, dict[str, list[int]]]:
    """A style: the first-answer pass of yesterday (local day) and of the 7 days."""
    yesterday = now.astimezone().date() - timedelta(days=1)
    styles = sorted({str(e.get("style")) for e in entries})
    out = {}
    for style in styles:
        mine = [e for e in entries if str(e.get("style")) == style]
        day = [e for e in mine if _at(e["at"]).astimezone().date() == yesterday]
        out[style] = {"yesterday": list(first_pass(day)), "week": list(first_pass(mine))}
    return out


def _share(p: Sequence[int]) -> str:
    return f"{p[0]}/{p[1]}" if p[1] else "—"


def rate_lines(found: dict[str, dict[str, list[int]]]) -> list[str]:
    """`lively-comedy: yesterday 2/3, 7 days 5/9` a style."""
    return [
        f"{s}: yesterday {_share(r['yesterday'])}, 7 days {_share(r['week'])}"
        for s, r in found.items()
    ]


def summary(entries: list[dict[str, Any]], now: datetime) -> str:
    """The week's work for the learning job: plans, rates, the rules failed first and where."""
    passed, total = first_pass(entries)
    lines = [
        f"{total} plan(s) in {DAYS} days, {passed} passed on the first answer.",
        *rate_lines(rates(entries, now)),
    ]
    for rule, ids in candidates(entries).items():
        lines.append(f"## Rule `{rule}`: failed the first answer in {len(ids)} plans")
        for e in entries:
            if str(e["plan_id"]) in ids:
                said = [p for p in e.get("problems", []) if p.startswith(rule)]
                lines.append(
                    f"- work:{e['plan_id']} (style {e.get('style')}, {e.get('answers')} "
                    f"answers, {'passed' if e.get('passed') else 'failed'}): "
                    + ("; ".join(said) or "no text kept")
                )
    return "\n".join(lines)


def _store_path(git_dir: Path) -> Path:
    return git_dir / "director" / "work.json"


def load_store(git_dir: Path) -> dict[str, Any]:
    path = _store_path(git_dir)
    if not path.is_file():
        return {"days": {}, "lessons": {}}
    doc: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    doc.setdefault("days", {})
    doc.setdefault("lessons", {})
    return doc


def save_store(git_dir: Path, doc: dict[str, Any]) -> None:
    path = _store_path(git_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def remember(
    git_dir: Path, now: datetime, entries: list[dict[str, Any]], kept: Sequence[str]
) -> dict[str, Any]:
    """Keep today's rates and each new work lesson's rate before it; fill in the rate 7 days
    after for lessons old enough. The store as it is now."""
    doc = load_store(git_dir)
    doc["days"][now.astimezone().date().isoformat()] = rates(entries, now)
    before = list(first_pass(entries))
    for lesson_id in kept:
        doc["lessons"][lesson_id] = {"kept": now.isoformat(timespec="seconds"), "before": before}
    for entry in doc["lessons"].values():
        start = _at(entry["kept"])
        if entry.get("after") is None and now - start >= timedelta(days=DAYS):
            entry["after"] = list(first_pass(read(start, start + timedelta(days=DAYS))))
    save_store(git_dir, doc)
    return doc


def lesson_lines(doc: dict[str, Any]) -> list[str]:
    """`<id>: before 2/9, after 7 days 6/8` (or when the after comes) a work lesson."""
    lines = []
    for lesson_id, e in sorted(doc.get("lessons", {}).items()):
        after = (
            _share(e["after"])
            if e.get("after") is not None
            else f"waits until {(_at(e['kept']) + timedelta(days=DAYS)).date()}"
        )
        lines.append(f"{lesson_id}: before {_share(e['before'])}, after 7 days {after}")
    return lines
