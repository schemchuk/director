"""The calls behind the CLI and the MCP tools (T08): files in, results out, no printing.

Bad input (an invalid file, an unknown style, a bad `avoid`, the live clone off `main`)
raises `InputError`; the CLI turns it into exit 2, the MCP server into a tool error.
A model failure in `direct_file` stays `brain.claude.ClaudeError` (CLI exit 3).
"""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from director import check, contracts, direct, knowledge, lessons, live, parts, work


class InputError(Exception):
    """Bad input: `message` heads the report, `problems` (if any) follow one per line."""

    def __init__(self, message: str, problems: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.message = message
        self.problems = list(problems)

    def lines(self) -> list[str]:
        return [self.message, *(f"  - {p}" for p in self.problems)]


def _contract_error(err: contracts.ContractError) -> InputError:
    return InputError(f"{err.source}: invalid", err.problems)


def call_rules(
    avoid_text: Sequence[str],
    sounds_text: Sequence[str] = (),
    moves_text: Sequence[str] = (),
    places_path: Path | None = None,
) -> tuple[check.Rule, ...]:
    """The rules of this call only: `avoid`, `sounds`, `moves` and `places`, each when given;
    without `sounds`, a shot's `sound` must be English (T29)."""
    try:
        rules: tuple[check.Rule | None, ...] = (
            check.avoid_rule(avoid_text),
            check.sounds_rule(sounds_text),
            check.moves_rule(moves_text),
            check.places_rule(read_places(places_path)) if places_path else None,
        )
    except ValueError as err:
        raise InputError(f"director: {err}") from err
    if rules[1] is None:  # no project sounds: free text, in English (T29)
        rules = (*rules, check.english_sounds_rule())
    return tuple(r for r in rules if r is not None)


def read_places(path: Path) -> Any:
    """The project's places file: YAML, a list of `{id, about}`."""
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as err:
        raise InputError(f"director: places file {path}: {err.strerror or err}") from err
    except yaml.YAMLError as err:
        raise InputError(f"director: places file {path}: not YAML ({err})") from err


def styles() -> list[dict[str, Any]]:
    """The catalogue as plain data."""
    try:
        return [asdict(s) for s in knowledge.styles()]
    except knowledge.KnowledgeError as err:
        raise InputError(f"director: {err}") from err


def check_files(
    plan_path: Path,
    script_path: Path,
    style_id: str | None = None,
    avoid_text: Sequence[str] = (),
    sounds_text: Sequence[str] = (),
    moves_text: Sequence[str] = (),
    places_path: Path | None = None,
) -> dict[str, Any]:
    """The verdict on a plan file: ok, style, rule ids, failures."""
    extra = call_rules(avoid_text, sounds_text, moves_text, places_path)
    try:
        contracts.validate_file("plan", plan_path, script_path)
        plan = contracts.load(plan_path)
        style = knowledge.style(style_id or plan["style"])
        rules = style.ruleset(knowledge.rules()) + list(extra)
    except contracts.ContractError as err:
        raise _contract_error(err) from err
    except knowledge.KnowledgeError as err:
        raise InputError(f"director: {err}") from err
    failures = check.run(plan, contracts.load(script_path), rules)
    return {
        "ok": not failures,
        "style": style.id,
        "rules": [r.id for r in rules],
        "failures": [f.as_dict() for f in failures],
    }


def kept_parts(script: Any, reuse: Sequence[tuple[Path, Path]]) -> tuple[direct.Kept, ...]:
    """The parts of a long script kept from reels: each `reuse` pair is a reel's stored plan
    and that reel's script; the plan goes to the part whose `reel` is its script's id."""
    kept = []
    for plan_path, reel_path in reuse:
        try:
            contracts.validate_file("plan", plan_path, reel_path)
        except contracts.ContractError as err:
            raise _contract_error(err) from err
        plan, reel = contracts.load(plan_path), contracts.load(reel_path)
        part = next((p for p in parts.of(script) if p.get("reel") == reel["id"]), None)
        if part is None:
            raise InputError(
                f"director: {plan_path}: no part of the script is kept from {reel['id']}"
            )
        try:
            shots = parts.readdress(script, part, reel, plan)
        except ValueError as err:
            raise InputError(f"director: {err}") from err
        kept.append(direct.Kept(part["id"], plan["id"], shots))
    return tuple(kept)


@dataclass
class Directed:
    """What `direct_file` gives back: the direction and a warning from the live pull."""

    direction: direct.Direction
    warning: str | None


def direct_file(
    script_path: Path,
    asker: direct.Asker,
    style_id: str | None = None,
    major: str = "v1",
    avoid_text: Sequence[str] = (),
    out: Path | None = None,
    sounds_text: Sequence[str] = (),
    moves_text: Sequence[str] = (),
    places_path: Path | None = None,
    reuse: Sequence[tuple[Path, Path]] = (),
) -> Directed:
    """Direct a script file; write the plan to `out` if given. `reuse`: (plan, script) of
    reels whose plans a long script's parts keep."""
    extra = call_rules(avoid_text, sounds_text, moves_text, places_path)
    try:
        warning = live.before_direct()
    except live.LiveError as err:
        raise InputError(f"director: {err}") from err
    try:
        contracts.validate_file("script", script_path)
        script = contracts.load(script_path)
        contract = contracts.pick({"contract": f"shotplan/{major}"}, "shotplan", "--contract")
        style_id = style_id or script.get("style")
        if not style_id:
            raise InputError("director: the script names no style; give --style")
        knowledge.style(style_id)
    except contracts.ContractError as err:
        raise _contract_error(err) from err
    except knowledge.KnowledgeError as err:
        raise InputError(f"director: {err}") from err
    kept = kept_parts(script, reuse)
    result = direct.direct(script, style_id, asker, contract=str(contract), extra=extra, kept=kept)
    if out is not None:
        out.write_text(json.dumps(result.plan, ensure_ascii=False, indent=2) + "\n", "utf-8")
    flags = {
        "avoid": list(avoid_text),
        "sounds": list(sounds_text),
        "moves": list(moves_text),
        "places": str(places_path) if places_path else None,
        "reuse": [str(plan) for plan, _ in reuse],
    }
    logged = work.record(result, script, flags, script_path)  # T22: its own work
    return Directed(result, "; ".join(w for w in (warning, logged) if w) or None)


def kept_lessons() -> list[dict[str, Any]]:
    """Lessons in effect now, newest first (rolled-back ones left out)."""
    try:
        return [e for e in lessons.history() if e["state"] == "kept"]
    except live.LiveError:  # an installed package without its git checkout
        return []
