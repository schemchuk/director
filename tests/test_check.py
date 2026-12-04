import json
import re
from pathlib import Path

import pytest

from director import check, contracts, knowledge
from director.cli import main

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "schema" / "samples"
RULES = knowledge.rules()
EXAMPLES = [(r, e) for r in RULES for e in knowledge.examples(r.id)]


def example_id(item: tuple[check.Rule, knowledge.Example]) -> str:
    rule, example = item
    return f"{rule.id}/{example.path.parent.name}/{example.path.stem}"


def test_rules_load() -> None:
    """The seed rules stay (AC1-AC3 rest on them); a lesson may add rules or tune them."""
    assert {
        "hook-first",
        "line-fits",
        "line-has-shot",
        "not-one-frame",
        "payoff-has-shot",
        "total-length",
    } <= {r.id for r in RULES}


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.id)
def test_every_rule_has_a_pass_and_a_fail_example(rule: check.Rule) -> None:
    verdicts = {e.passes for e in knowledge.examples(rule.id)}
    assert verdicts == {True, False}


@pytest.mark.parametrize("item", EXAMPLES, ids=example_id)
def test_example_meets_its_verdict(item: tuple[check.Rule, knowledge.Example]) -> None:
    rule, example = item
    contracts.validate(example.script, "script")
    contracts.validate(example.plan, "plan", script=example.script)  # fails by rule, not schema
    failures = check.run(example.plan, example.script, [rule])
    assert not failures if example.passes else failures, [str(f) for f in failures]


def test_sample_plan_passes_every_rule() -> None:
    plan = json.loads((SAMPLES / "shotplan.v1.json").read_text(encoding="utf-8"))
    assert check.run(plan, knowledge.sample_script(), RULES) == []


def test_one_frame_dialogue_fails_the_core_rules() -> None:
    """The shape of AC2: all dialogue in one fixed frame."""
    example = next(e for r, e in EXAMPLES if e.path.stem == "one-frame")
    failed = {f.rule for f in check.run(example.plan, example.script, RULES)}
    assert {"not-one-frame", "line-has-shot", "payoff-has-shot"} <= failed


def test_failure_names_rule_shot_and_why() -> None:
    example = next(e for r, e in EXAMPLES if e.path.stem == "payoff-under-talk")
    rule = next(r for r in RULES if r.id == "payoff-has-shot")
    [failure] = check.run(example.plan, example.script, [rule])
    assert failure.as_dict() == {
        "rule": "payoff-has-shot",
        "shot": "s4",
        "why": "silent payoff a1 shares the shot with lines l3; show it in its own shot",
    }


def write_rule(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "r.yaml"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("primitive: judge_taste\nreason: x\n", "primitive 'judge_taste' is not one of"),
        ("primitive: min_shots\n", "needs a `reason`"),
        ("primitive: min_shots\nreason: x\nparams: {mins: 2}\n", "has no parameter 'mins'"),
        ("primitive: min_shots\nreason: x\nparams: {count: 2.5}\n", "count must be int"),
        ("primitive: payoff_has_shot\nreason: x\nparams: {silent: 1}\n", "silent must be bool"),
        ("primitive: min_shots\nreason: x\nstyle: y\n", "unknown field(s) style"),
        ("- a list\n", "a rule is a mapping"),
    ],
)
def test_bad_rule_is_refused(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(knowledge.KnowledgeError, match=re.escape(message)):
        knowledge.load_rule(write_rule(tmp_path, text))


def test_float_parameter_takes_an_int(tmp_path: Path) -> None:
    rule = knowledge.load_rule(
        write_rule(tmp_path, "primitive: total_length\nreason: x\nparams: {tolerance: 1}\n")
    )
    assert rule.params == {"tolerance": 1}


def cli(*args: str) -> list[str]:
    return [str(SAMPLES / "shotplan.v1.json"), "--script", str(SAMPLES / "script.v1.json"), *args]


def test_cli_check_passes_the_sample(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", *cli()]) == 0
    assert capsys.readouterr().out.endswith(": pass (lively-comedy, 8 rules)\n")


def test_cli_check_fails_with_reasons(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    example = next(e for r, e in EXAMPLES if e.path.stem == "one-frame")
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(example.plan), encoding="utf-8")
    assert main(["check", str(plan), "--script", str(SAMPLES / "script.v1.json"), "--json"]) == 1
    verdict = json.loads(capsys.readouterr().out)
    assert verdict["ok"] is False
    assert {(f["rule"], f["shot"]) for f in verdict["failures"]} >= {
        ("not-one-frame", None),
        ("line-has-shot", "s1"),
    }


def test_cli_check_refuses_an_invalid_plan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = tmp_path / "plan.json"
    plan.write_text('{"contract": "shotplan/v9"}', encoding="utf-8")
    assert main(["check", str(plan), "--script", str(SAMPLES / "script.v1.json")]) == 2
    assert "unknown major" in capsys.readouterr().err
