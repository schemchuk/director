"""Knowledge as plain files (ADR 001): rules now; styles and craft notes come later.

A rule is `knowledge/rules/<id>.yaml`:

    primitive: min_shots      # a function of `director.check`
    params: {count: 3}        # its keyword parameters; left out, the defaults hold
    reason: why the rule exists

Its examples are `examples/rules/<id>/{pass,fail}/*.json`, each `{"plan": ..., "script": ...}`;
with no `script`, the generic sample script is used.
"""

import inspect
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from director.check import PRIMITIVES, Doc, Rule
from director.resources import data_dir, repo_dir

_FIELDS = {"primitive", "params", "reason"}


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


def load_rule(path: Path) -> Rule:
    source = str(path)
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as err:
        raise KnowledgeError(f"{source}: not YAML: {err}") from None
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
    return Rule(path.stem, name, _params(source, name, doc.get("params")), reason.strip())


def rules(folder: Path | None = None) -> list[Rule]:
    """All rules, in file name order."""
    folder = folder or data_dir("knowledge") / "rules"
    return [load_rule(p) for p in sorted(folder.glob("*.yaml"))]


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


def examples(rule_id: str, folder: Path | None = None) -> list[Example]:
    """A rule's examples, pass ones first. They live in the repo, not in the package."""
    folder = folder or repo_dir() / "examples" / "rules"
    found = []
    for verdict in ("pass", "fail"):
        for path in sorted((folder / rule_id / verdict).glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            script = doc.get("script") or sample_script()
            found.append(Example(path, verdict == "pass", doc["plan"], script))
    return found
