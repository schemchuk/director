"""Checks the director wants and has no primitive for (T23): `knowledge/wanted-checks.yaml`.

A learning round that finds a lesson needing a check no primitive has names it in its
answer (`wanted_checks`). Each is added here once, with what it checks, where the need came
from and when it was first asked; a repeat (same id) only counts up `times`. A primitive
is code: the producer reads this file and writes the task. The Monday message names the
ones first asked that week. Lessons never write this file (it is not under a knowledge
subfolder); the round commits it as `chore(knowledge): ...` and pushes.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from director import lessons, live

PATH = "knowledge/wanted-checks.yaml"
ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
HEAD = """\
# Checks the learning rounds asked for that no check primitive has (T23). A primitive is
# code: the producer reads this file and writes the task in docs/03-tasks.md. Kept by
# `director.wanted`: an entry is added once and counted on a repeat; lessons never write it.
"""


class WantedError(Exception):
    """The file or an asked need is not in the format."""


@dataclass
class Wanted:
    id: str
    checks: str
    source: str
    first_asked: date
    times: int = 1


def _one(doc: Any, where: str) -> Wanted:
    if not isinstance(doc, dict) or set(doc) != {"id", "checks", "source", "first_asked", "times"}:
        raise WantedError(f"{where}: needs exactly id, checks, source, first_asked, times")
    if not isinstance(doc["id"], str) or not ID.match(doc["id"]):
        raise WantedError(f"{where}: id {doc['id']!r} is not 3-64 lower-case letters and dashes")
    for key in ("checks", "source"):
        if not isinstance(doc[key], str) or not doc[key].strip():
            raise WantedError(f"{where}: {key} must be text")
    if not isinstance(doc["first_asked"], date):
        raise WantedError(f"{where}: first_asked must be a date, YYYY-MM-DD")
    if not isinstance(doc["times"], int) or doc["times"] < 1:
        raise WantedError(f"{where}: times must be a whole number from 1")
    return Wanted(doc["id"], doc["checks"].strip(), doc["source"].strip(), doc["first_asked"],
                  doc["times"])  # fmt: skip


def load(root: Path) -> list[Wanted]:
    """The file, checked; none when it is not there yet."""
    path = root / PATH
    if not path.is_file():
        return []
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    except yaml.YAMLError as err:
        raise WantedError(f"{PATH}: not YAML ({err})") from None
    if not isinstance(doc, list):
        raise WantedError(f"{PATH}: must be a list")
    found = [_one(d, f"{PATH} entry {n}") for n, d in enumerate(doc, 1)]
    ids = [w.id for w in found]
    if len(ids) != len(set(ids)):
        raise WantedError(f"{PATH}: an id is listed twice")
    return found


def dump(found: list[Wanted]) -> str:
    body = yaml.safe_dump([asdict(w) for w in found], allow_unicode=True, sort_keys=False)
    return HEAD + body


def asked(answer: dict[str, Any]) -> list[dict[str, str]]:
    """The needs a round's answer names, in the shape `{id, checks, source}`; bad ones out."""
    out = []
    for doc in answer.get("wanted_checks") or []:
        if (
            isinstance(doc, dict)
            and isinstance(doc.get("id"), str)
            and ID.match(doc["id"])
            and all(isinstance(doc.get(k), str) and doc[k].strip() for k in ("checks", "source"))
        ):
            out.append({k: " ".join(doc[k].split()) for k in ("id", "checks", "source")})
    return out


def add(root: Path, needs: list[dict[str, str]], now: datetime) -> tuple[list[str], list[str]]:
    """Add the new needs, count the repeats, commit and push the file. (new ids, repeated)."""
    if not needs:
        return [], []
    found = load(root)
    by_id = {w.id: w for w in found}
    new, again = [], []
    for need in needs:
        if need["id"] in by_id:
            if need["id"] not in again:
                by_id[need["id"]].times += 1
                again.append(need["id"])
            continue
        w = Wanted(need["id"], need["checks"], need["source"], now.date())
        found.append(w)
        by_id[w.id] = w
        new.append(w.id)
    (root / PATH).write_text(dump(found), encoding="utf-8")
    live.git(root, "add", "--", PATH)
    subject = f"chore(knowledge): wanted checks, new {len(new)}, asked again {len(again)}"
    live.git(root, "commit", "--quiet", "-m", subject)
    lessons.push(root, "origin" if "origin" in live.git(root, "remote").split() else None)
    return new, again


def since(root: Path, day: date) -> list[Wanted]:
    """The needs first asked on or after a day."""
    try:
        return [w for w in load(root) if w.first_asked >= day]
    except WantedError:
        return []
