"""Versioned JSON contracts (ADR 002, ADR 010): load, pick the schema by major, validate.

A document names its contract in `contract`, for example `shotplan/v1` or `shotplan/v1.2`.
The schema is picked by name and major; a minor is read by the same schema. An unknown
major is refused. After the schema, the ids are checked: unique, and a plan's shots point
only at beats, lines, actions and cast of its script.
"""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from director.resources import data_dir

KINDS = {"script": "script", "plan": "shotplan", "findings": "findings"}

_CONTRACT = re.compile(r"^(?P<name>[a-z]+)/v(?P<major>[0-9]+)(\.[0-9]+)?$")


class ContractError(Exception):
    """A document does not meet its contract. `problems` holds one line per problem."""

    def __init__(self, source: str, problems: Iterable[str]) -> None:
        self.source = source
        self.problems = list(problems)
        super().__init__(f"{source}: " + "; ".join(self.problems))


@dataclass(frozen=True)
class Contract:
    name: str
    major: int

    def __str__(self) -> str:
        return f"{self.name}/v{self.major}"


def schema_dir() -> Path:
    return data_dir("schema")


def known(name: str) -> list[int]:
    """Majors of a contract this director can read, lowest first."""
    majors = []
    for path in schema_dir().glob(f"{name}.v*.json"):
        match = re.fullmatch(rf"{re.escape(name)}\.v([0-9]+)\.json", path.name)
        if match:
            majors.append(int(match.group(1)))
    return sorted(majors)


@cache
def schema(contract: Contract) -> dict[str, Any]:
    path = schema_dir() / f"{contract.name}.v{contract.major}.json"
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def pick(doc: Any, name: str, source: str = "document") -> Contract:
    """Read the contract field and return the schema to use, or raise ContractError."""
    value = doc.get("contract") if isinstance(doc, dict) else None
    if not isinstance(value, str):
        raise ContractError(source, [f"no `contract` field; expected {name}/v<major>"])
    match = _CONTRACT.match(value)
    if not match or match.group("name") != name:
        raise ContractError(source, [f"contract is {value!r}; expected {name}/v<major>"])
    major = int(match.group("major"))
    majors = known(name)
    if major not in majors:
        readable = ", ".join(f"{name}/v{m}" for m in majors)
        raise ContractError(source, [f"unknown major {value!r}; this director reads {readable}"])
    return Contract(name, major)


def load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ContractError(str(path), ["file not found"]) from None
    except json.JSONDecodeError as err:
        raise ContractError(str(path), [f"not JSON: {err}"]) from None


def _where(parts: Iterable[str | int]) -> str:
    text = ""
    for part in parts:
        text += f"[{part}]" if isinstance(part, int) else (f".{part}" if text else part)
    return text or "(top)"


def _schema_problems(doc: Any, contract: Contract) -> list[str]:
    validator = Draft202012Validator(schema(contract), format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [f"{_where(e.absolute_path)}: {e.message}" for e in errors]


def _duplicates(ids: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    dups: list[str] = []
    for item in ids:
        if item in seen and item not in dups:
            dups.append(item)
        seen.add(item)
    return dups


def script_ids(script: dict[str, Any]) -> dict[str, set[str]]:
    """Ids a plan may point at: beats, lines, actions (payoffs among them), cast."""
    ids: dict[str, set[str]] = {"beat": set(), "line": set(), "action": set(), "cast": set()}
    ids["cast"] = {c["id"] for c in script["cast"]}
    for beat in script["beats"]:
        ids["beat"].add(beat["id"])
        for event in beat["events"]:
            ids[event["kind"]].add(event["id"])
    return ids


def _script_problems(script: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    cast = [c["id"] for c in script["cast"]]
    events = [e for b in script["beats"] for e in b["events"]]
    for dup in _duplicates(cast):
        problems.append(f"cast: id {dup!r} is used twice")
    beat_and_events = [b["id"] for b in script["beats"]] + [e["id"] for e in events]
    for dup in _duplicates(beat_and_events):
        problems.append(f"beats: id {dup!r} is used twice")
    for i, beat in enumerate(script["beats"]):
        for j, event in enumerate(beat["events"]):
            where = f"beats[{i}].events[{j}]"
            people = [event["speaker"]] if event["kind"] == "line" else event.get("who", [])
            for who in people:
                if who not in cast:
                    problems.append(f"{where}: {who!r} is not in the cast")
    return problems + _parts_problems(script)


def _parts_problems(script: dict[str, Any]) -> list[str]:
    """A long script's parts (script/v1.3) hold every beat once, in the beats' order."""
    if "parts" not in script:
        return []
    problems = [
        f"parts: id {d!r} is used twice" for d in _duplicates(p["id"] for p in script["parts"])
    ]
    told = [beat for part in script["parts"] for beat in part["beats"]]
    beats = [b["id"] for b in script["beats"]]
    if told != beats:
        problems.append(
            f"parts: they hold beats {', '.join(told)}; they must hold every beat once, in "
            f"order: {', '.join(beats)}"
        )
    return problems


def _plan_problems(plan: dict[str, Any], script: dict[str, Any] | None) -> list[str]:
    problems: list[str] = []
    shots = plan["shots"]
    for dup in _duplicates(s["id"] for s in shots):
        problems.append(f"shots: id {dup!r} is used twice")
    for i in range(1, len(shots)):
        if shots[i]["start_s"] < shots[i - 1]["start_s"]:
            problems.append(f"shots[{i}]: starts before the shot ahead of it")
    if script is None:
        return problems
    if plan["script_id"] != script["id"]:
        problems.append(f"script_id: {plan['script_id']!r} but the script is {script['id']!r}")
    ids = script_ids(script)
    for i, shot in enumerate(shots):
        refs = [("beat", "beat_id", [shot["beat_id"]])]
        refs.append(("line", "line_ids", shot.get("line_ids", [])))
        refs.append(("action", "action_ids", shot.get("action_ids", [])))
        refs.append(("cast", "frame", [f["who"] for f in shot["frame"]]))
        refs.append(("cast", "moves", [m["who"] for m in shot.get("moves", [])]))
        for kind, field, values in refs:
            for value in values:
                if value not in ids[kind]:
                    problems.append(f"shots[{i}].{field}: unknown {kind} {value!r} in the script")
    told = {p["id"] for p in script.get("parts", [])}
    named = [("parts", p["id"]) for p in plan.get("parts", [])]
    named += [("breaks", b["part_id"]) for b in plan.get("breaks", [])]
    for field, part in named:
        if part not in told:
            problems.append(f"{field}: unknown part {part!r} in the script")
    return problems


def validate(doc: Any, kind: str, source: str = "document", script: Any = None) -> Contract:
    """Validate a document of a kind (`script`, `plan`, `findings`); raise ContractError.

    For a plan, a script (already valid) makes the shots' ids be checked against it.
    """
    contract = pick(doc, KINDS[kind], source)
    problems = _schema_problems(doc, contract)
    if not problems and kind == "script":
        problems = _script_problems(doc)
    if not problems and kind == "plan":
        problems = _plan_problems(doc, script)
    if problems:
        raise ContractError(source, problems)
    return contract


def validate_file(kind: str, path: Path, script_path: Path | None = None) -> Contract:
    script = None
    if script_path is not None:
        script = load(script_path)
        validate(script, "script", str(script_path))
    return validate(load(path), kind, str(path), script)
