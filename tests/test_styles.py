import json
import re
from pathlib import Path

import pytest

from director import check, contracts, knowledge
from director.cli import main

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "schema" / "samples"
BASE = knowledge.rules()
STYLES = knowledge.styles()
EXAMPLES = [(s, e) for s in STYLES for e in knowledge.examples(s.id, kind="styles")]


def sample_plan() -> check.Doc:
    plan: check.Doc = json.loads((SAMPLES / "shotplan.v1.json").read_text(encoding="utf-8"))
    return plan


def test_catalogue_has_the_first_two_styles() -> None:
    assert {"action-ad", "lively-comedy"} <= {s.id for s in STYLES}


@pytest.mark.parametrize("style", STYLES, ids=lambda s: s.id)
def test_every_style_has_a_pass_and_a_fail_example(style: knowledge.Style) -> None:
    assert {e.passes for e in knowledge.examples(style.id, kind="styles")} == {True, False}


@pytest.mark.parametrize(
    "item", EXAMPLES, ids=lambda i: f"{i[0].id}/{i[1].path.parent.name}/{i[1].path.stem}"
)
def test_style_example_meets_its_verdict(item: tuple[knowledge.Style, knowledge.Example]) -> None:
    style, example = item
    contracts.validate(example.plan, "plan", script=example.script)
    failures = check.run(example.plan, example.script, style.ruleset(BASE))
    assert not failures if example.passes else failures, [str(f) for f in failures]


def test_same_plan_passes_one_style_and_fails_the_other() -> None:
    """Base for AC3 and AC6: the style, not only the base rules, judges a plan."""
    plan, script = sample_plan(), knowledge.sample_script()
    assert check.run(plan, script, knowledge.style("lively-comedy").ruleset(BASE)) == []
    failed = {f.rule for f in check.run(plan, script, knowledge.style("action-ad").ruleset(BASE))}
    assert failed and failed & {r.id for r in knowledge.style("action-ad").rules}


def test_style_tunes_a_base_rule_and_adds_its_own() -> None:
    """The values are knowledge (lessons may change them); the merge is what is tested."""
    style = knowledge.style("action-ad")
    ruleset = {r.id: r for r in style.ruleset(BASE)}
    assert style.tuning and style.rules
    for rule_id, params in style.tuning.items():
        base = next(r for r in BASE if r.id == rule_id)
        assert ruleset[rule_id].params == base.params | params
    assert all(r.id.startswith("action-ad/") and r.id in ruleset for r in style.rules)


def shots(*specs: tuple[float, str]) -> check.Doc:
    out, start = [], 0.0
    for i, (length, size) in enumerate(specs, 1):
        out.append({"id": f"s{i}", "start_s": start, "length_s": length, "size": size})
        start += length
    return {"shots": out}


def test_shot_length_range_names_short_and_long_shots() -> None:
    plan = shots((0.2, "close"), (1, "wide"), (5, "close"))
    problems = check.shot_length_range(plan, {}, min_s=0.5, max_s=4)
    assert [(p.shot, p.why) for p in problems] == [
        ("s1", "runs 0.2 s; the style holds a shot 0.5 s or more"),
        ("s3", "runs 5 s; the style cuts by 4 s"),
    ]


def test_cut_rhythm_finds_a_slow_mean_and_a_run_of_one_size() -> None:
    plan = shots((3, "close"), (3, "close"), (3, "close"), (3, "wide"))
    problems = check.cut_rhythm(plan, {}, mean_max_s=2, same_size_run=2)
    assert [(p.shot, p.why) for p in problems] == [
        (None, "the mean shot runs 3 s; the style keeps it 2 s or less"),
        ("s3", "3 close shots in a row (s1, s2, s3); change the size by shot 3"),
    ]
    assert check.cut_rhythm(plan, {}, mean_max_s=3, same_size_run=0) == []


def test_cut_rhythm_finds_a_run_at_the_end() -> None:
    plan = shots((1, "wide"), (1, "close"), (1, "close"), (1, "close"))
    [problem] = check.cut_rhythm(plan, {}, same_size_run=2)
    assert problem.shot == "s4"


GOOD = """
name: N
summary: S
pace: P
payoff: Y
sizes: [close]
moves: [static]
transitions: [cut]
"""


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ("tempo: x\n", "unknown field(s) tempo"),
        ("rules: {not-one-frame: {params: {count: 2}, reason: x}}\n", "tuned by `params` alone"),
        ("rules: {not-one-frame: {params: {cnt: 2}}}\n", "has no parameter 'cnt'"),
        ("rules: {x: {primitive: judge_taste, reason: r}}\n", "primitive 'judge_taste'"),
        ("rules: [a]\n", "`rules` maps rule ids"),
    ],
)
def test_bad_style_is_refused(tmp_path: Path, extra: str, message: str) -> None:
    path = tmp_path / "s.yaml"
    path.write_text(GOOD + extra, encoding="utf-8")
    with pytest.raises(knowledge.KnowledgeError, match=re.escape(message)):
        knowledge.load_style(path, BASE)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("sizes: [close]", "sizes: [huge]", "'huge' is not a shot size"),
        ("moves: [static]", "moves: []", "`moves` is a list of shot moves"),
        ("pace: P", "pace: ''", "a style needs `pace`"),
    ],
)
def test_style_lists_and_text_are_checked(tmp_path: Path, old: str, new: str, message: str) -> None:
    path = tmp_path / "s.yaml"
    path.write_text(GOOD.replace(old, new), encoding="utf-8")
    with pytest.raises(knowledge.KnowledgeError, match=re.escape(message)):
        knowledge.load_style(path, BASE)


def test_unknown_style_is_refused() -> None:
    with pytest.raises(knowledge.KnowledgeError, match="not in the catalogue"):
        knowledge.style("noir")


def test_cli_styles_lists_the_catalogue(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["styles"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(":")[0] for line in lines] == [s.id for s in STYLES]


def test_cli_styles_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["styles", "--json"]) == 0
    found = {s["id"]: s for s in json.loads(capsys.readouterr().out)}
    assert found["lively-comedy"]["sizes"]
    own = [r.id for r in knowledge.style("action-ad").rules]
    assert [r["id"] for r in found["action-ad"]["rules"]] == own


def check_args(*extra: str) -> list[str]:
    plan, script = SAMPLES / "shotplan.v1.json", SAMPLES / "script.v1.json"
    return ["check", str(plan), "--script", str(script), *extra]


def test_cli_check_by_another_style(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(check_args("--style", "action-ad", "--json")) == 1
    verdict = json.loads(capsys.readouterr().out)
    assert verdict["style"] == "action-ad" and not verdict["ok"]


def test_cli_check_refuses_an_unknown_style(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(check_args("--style", "noir")) == 2
    assert "not in the catalogue" in capsys.readouterr().err
