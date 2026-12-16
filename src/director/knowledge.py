"""Knowledge as plain files (ADR 001): rules, styles and craft notes.

A rule is `knowledge/rules/<id>.yaml`:

    primitive: min_shots      # a function of `director.check`
    params: {count: 3}        # its keyword parameters; left out, the defaults hold
    reason: why the rule exists
    opt_in: true              # optional: holds only in a style that names it (T24)

A style is `knowledge/styles/<id>.yaml` (spec F3): its direction choices in words and
lists for the model (`name`, `summary`, `pace`, `sizes`, `moves`, `transitions`, `payoff`),
and under `rules` what the check adds for it: a base rule id with only `params` tunes that
rule (and switches on an `opt_in` one, `params: {}` when nothing is tuned); any other id is a
rule of the style (primitive, params, reason), named `<style>/<id>`.

Examples are `examples/rules/<id>/` and `examples/styles/<id>/`, each with `{pass,fail}/*.json`
holding `{"plan": ..., "script": ...}`; with no `script`, the generic sample script is used,
and a `script` that is a string is a path to a script file, from the example's folder.
A rule's examples are checked by that rule alone, a style's by the whole set of the style.

A craft note is `knowledge/craft/<id>.md`: direction craft in words for the direct prompt.
It opens with `# Title`, then a `Source:` paragraph naming where it was rewritten from.
"""

import inspect
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from director.check import PRIMITIVES, Doc, Rule
from director.contracts import Contract, schema
from director.resources import data_dir, repo_dir

_FIELDS = {"primitive", "params", "reason", "opt_in"}
_STYLE_TEXT = ("name", "summary", "pace", "payoff")
_STYLE_LISTS = {"sizes": "size", "moves": "move", "transitions": "transition"}


class KnowledgeError(Exception):
    """A knowledge file is wrong. The message names the file and the problem."""


def _params(source: str, name: str, given: Any) -> dict[str, Any]:
    if given is None:
        return {}
    if not isinstance(given, dict):
        raise KnowledgeError(f"{source}: params must be a mapping")
    accepted = {
        p.name: p.default
        for p in inspect.signature(PRIMITIVES[name]).parameters.values()
        if p.kind is inspect.Parameter.KEYWORD_ONLY
    }
    for key, value in given.items():
        if key not in accepted:
            known = ", ".join(accepted) or "none"
            raise KnowledgeError(f"{source}: {name} has no parameter {key!r} (it takes {known})")
        default = accepted[key]
        if isinstance(default, bool):
            ok = isinstance(value, bool)
        else:  # a number; a float parameter takes an int too
            kinds = (int, float) if isinstance(default, float) else (int,)
            ok = isinstance(value, kinds) and not isinstance(value, bool)
        if not ok:
            raise KnowledgeError(f"{source}: {key} must be {type(default).__name__}, not {value!r}")
    return dict(given)


def _yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as err:
        raise KnowledgeError(f"{path}: not YAML: {err}") from None


def load_rule(path: Path) -> Rule:
    return _rule(str(path), path.stem, _yaml(path))


def _rule(source: str, rule_id: str, doc: Any) -> Rule:
    if not isinstance(doc, dict):
        raise KnowledgeError(f"{source}: a rule is a mapping")
    extra = set(doc) - _FIELDS
    if extra:
        raise KnowledgeError(f"{source}: unknown field(s) {', '.join(sorted(extra))}")
    name = doc.get("primitive")
    if name not in PRIMITIVES:
        raise KnowledgeError(
            f"{source}: primitive {name!r} is not one of {', '.join(sorted(PRIMITIVES))}"
        )
    reason = doc.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise KnowledgeError(f"{source}: a rule needs a `reason`")
    opt_in = doc.get("opt_in", False)
    if not isinstance(opt_in, bool):
        raise KnowledgeError(f"{source}: opt_in must be true or false")
    return Rule(rule_id, name, _params(source, name, doc.get("params")), reason.strip(), opt_in)


def rules(folder: Path | None = None) -> list[Rule]:
    """All rules, in file name order."""
    folder = folder or data_dir("knowledge") / "rules"
    return [load_rule(p) for p in sorted(folder.glob("*.yaml"))]


@dataclass(frozen=True)
class Style:
    """A style of the catalogue: its choices in words, and the rules it adds or tunes."""

    id: str
    name: str
    summary: str
    pace: str
    payoff: str
    sizes: list[str]
    moves: list[str]
    transitions: list[str]
    tuning: dict[str, dict[str, Any]]
    rules: list[Rule]

    def ruleset(self, base: list[Rule]) -> list[Rule]:
        """The base rules with this style's tuning (an `opt_in` one only when the style names
        it), then the style's own rules."""
        held = [r for r in base if not r.opt_in or r.id in self.tuning]
        return [r.tuned(self.tuning.get(r.id, {})) for r in held] + self.rules


def _shot_enum(field: str) -> list[str]:
    shot = schema(Contract("shotplan", 1))["$defs"]["shot"]["properties"]
    values: list[str] = shot[field]["enum"]
    return values


def load_style(path: Path, base: list[Rule]) -> Style:
    source = str(path)
    doc = _yaml(path)
    if not isinstance(doc, dict):
        raise KnowledgeError(f"{source}: a style is a mapping")
    extra = set(doc) - {*_STYLE_TEXT, *_STYLE_LISTS, "rules"}
    if extra:
        raise KnowledgeError(f"{source}: unknown field(s) {', '.join(sorted(extra))}")
    text = {}
    for key in _STYLE_TEXT:
        value = doc.get(key)
        if not isinstance(value, str) or not value.strip():
            raise KnowledgeError(f"{source}: a style needs `{key}`")
        text[key] = " ".join(value.split())
    lists = {}
    for key, field in _STYLE_LISTS.items():
        value = doc.get(key)
        allowed = _shot_enum(field)
        if not isinstance(value, list) or not value:
            raise KnowledgeError(f"{source}: `{key}` is a list of shot {field}s")
        for item in value:
            if item not in allowed:
                raise KnowledgeError(
                    f"{source}: {item!r} is not a shot {field} (shotplan/v1: {', '.join(allowed)})"
                )
        lists[key] = list(value)
    known = {r.id: r for r in base}
    given = doc.get("rules") or {}
    if not isinstance(given, dict):
        raise KnowledgeError(f"{source}: `rules` maps rule ids to rules or tuning")
    tuning, own = {}, []
    for rule_id, body in given.items():
        where = f"{source}: rules.{rule_id}"
        if rule_id in known:
            if not isinstance(body, dict) or set(body) != {"params"}:
                raise KnowledgeError(f"{where}: a base rule is tuned by `params` alone")
            tuning[rule_id] = _params(where, known[rule_id].primitive, body["params"])
        else:
            own.append(_rule(where, f"{path.stem}/{rule_id}", body))
    return Style(
        id=path.stem,
        name=text["name"],
        summary=text["summary"],
        pace=text["pace"],
        payoff=text["payoff"],
        sizes=lists["sizes"],
        moves=lists["moves"],
        transitions=lists["transitions"],
        tuning=tuning,
        rules=own,
    )


def styles(folder: Path | None = None, base: list[Rule] | None = None) -> list[Style]:
    """The catalogue, in file name order."""
    folder = folder or data_dir("knowledge") / "styles"
    base = rules() if base is None else base
    return [load_style(p, base) for p in sorted(folder.glob("*.yaml"))]


def style(style_id: str) -> Style:
    found = {s.id: s for s in styles()}
    if style_id not in found:
        raise KnowledgeError(
            f"style {style_id!r} is not in the catalogue ({', '.join(sorted(found))})"
        )
    return found[style_id]


@dataclass(frozen=True)
class Example:
    path: Path
    passes: bool
    plan: Doc
    script: Doc


def sample_script() -> Doc:
    loaded: Doc = json.loads(
        (data_dir("schema") / "samples" / "script.v1.json").read_text(encoding="utf-8")
    )
    return loaded


def examples(name: str, folder: Path | None = None, kind: str = "rules") -> list[Example]:
    """A rule's (or with kind `styles`, a style's) examples, pass ones first. They live in
    the repo, not in the package."""
    folder = folder or repo_dir() / "examples" / kind
    found = []
    for verdict in ("pass", "fail"):
        for path in sorted((folder / name / verdict).glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            script = doc.get("script") or sample_script()
            if isinstance(script, str):
                script = json.loads((path.parent / script).read_text(encoding="utf-8"))
            found.append(Example(path, verdict == "pass", doc["plan"], script))
    return found


@dataclass(frozen=True)
class CraftNote:
    """A craft note: its title, where it comes from, and its text for the prompt."""

    id: str
    title: str
    source: str
    text: str


def load_craft(path: Path) -> CraftNote:
    text = path.read_text(encoding="utf-8").strip()
    head, _, rest = text.partition("\n")
    if not head.startswith("# ") or not head[2:].strip():
        raise KnowledgeError(f"{path}: a craft note opens with `# Title`")
    source, _, body = rest.strip().partition("\n\n")
    if not source.startswith("Source: "):
        raise KnowledgeError(f"{path}: a `Source:` paragraph follows the title")
    if not body.strip():
        raise KnowledgeError(f"{path}: the note has no text")
    return CraftNote(path.stem, head[2:].strip(), " ".join(source[8:].split()), text + "\n")


def craft(folder: Path | None = None) -> list[CraftNote]:
    """All craft notes, in file name order."""
    folder = folder or data_dir("knowledge") / "craft"
    return [load_craft(p) for p in sorted(folder.glob("*.md"))]
