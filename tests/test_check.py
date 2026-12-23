import json
import re
from pathlib import Path
from typing import Any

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
    assert capsys.readouterr().out.endswith(": pass (lively-comedy, 11 rules)\n")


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


def _line_plan(*shots: tuple[float, list[str]]) -> dict[str, object]:
    out, start = [], 0.0
    for i, (length, lines) in enumerate(shots, 1):
        out.append({"id": f"s{i}", "start_s": start, "length_s": length, "line_ids": lines})
        start += length
    return {"shots": out}


_LINES = {
    "beats": [
        {
            "events": [
                {"kind": "line", "id": "l0", "length_s": 2.1},
                {"kind": "line", "id": "l1", "length_s": 1.0},
                {"kind": "line", "id": "l2"},
            ]
        }
    ]
}


def test_line_fits_wants_a_tail_after_the_line() -> None:
    # Issue #24: reel 002's s2 ran 1.9 s for a 2.1 s line; the edit needs 2.35 s.
    assert check.line_fits(_line_plan((1.9, ["l0"])), _LINES)
    assert check.line_fits(_line_plan((2.1, ["l0"])), _LINES)
    assert not check.line_fits(_line_plan((2.35, ["l0"])), _LINES)


def test_line_fits_adds_a_breath_between_two_lines() -> None:
    # 2.1 + 0.25 + 1.0 + 0.25 = 3.6
    [problem] = check.line_fits(_line_plan((3.5, ["l0", "l1"])), _LINES)
    assert problem.shot == "s1" and "0.25 s between them" in problem.why
    assert not check.line_fits(_line_plan((3.6, ["l0", "l1"])), _LINES)


def test_line_fits_skips_lines_without_a_length() -> None:
    assert not check.line_fits(_line_plan((0.5, ["l2"])), _LINES)


def test_shot_length_range_lets_a_line_shot_hold_its_line() -> None:
    plan = _line_plan((2.35, ["l0"]), (2.35, []))
    [problem] = check.shot_length_range(plan, _LINES, min_s=0.4, max_s=2.0)
    assert problem.shot == "s2"


def test_cut_rhythm_leaves_speech_out_of_the_mean() -> None:
    # s1 needs 2.35 s for its line: 0.75 s over the 1.6 s mean is speech, not pace.
    plan: Any = _line_plan((2.35, ["l0"]), (1.2, []))
    plan["shots"][0]["size"], plan["shots"][1]["size"] = "close", "wide"
    assert not check.cut_rhythm(plan, _LINES, mean_max_s=1.6)  # (1.6 + 1.2) / 2
    plan["shots"][0]["length_s"] = 3.0  # held 0.65 s past its line: that counts
    assert check.cut_rhythm(plan, _LINES, mean_max_s=1.6)


def _framed(size: str, *frame: tuple[str, str], transition: str = "cut") -> dict[str, Any]:
    return {
        "size": size,
        "frame": [{"who": w, "where": p} for w, p in frame],
        "transition": transition,
    }


def _loop(*shots: dict[str, Any]) -> dict[str, Any]:
    return {"shots": [{"id": f"s{i}", **s} for i, s in enumerate(shots, 1)]}


def test_loop_match_passes_a_last_shot_like_the_first() -> None:
    plan = _loop(
        _framed("close", ("a", "left"), ("b", "right")),
        _framed("wide", ("a", "center")),
        _framed("close", ("b", "right"), ("a", "left"), transition="match_cut"),
    )
    assert check.loop_match(plan, {}) == []


def test_loop_match_finds_a_size_and_a_frame_that_jump() -> None:
    plan = _loop(
        _framed("close", ("a", "left")),
        _framed("medium", ("a", "right"), transition="match_cut"),
    )
    problems = check.loop_match(plan, {})
    assert [p.shot for p in problems] == ["s2", "s2"]
    assert "medium and the first close" in problems[0].why
    assert "frames a right and the first a left" in problems[1].why


def test_loop_match_leaves_a_reel_that_does_not_loop() -> None:
    plan = _loop(_framed("close", ("a", "left")), _framed("wide", transition="end"))
    assert check.loop_match(plan, {}) == []


_PAYOFF = {"beats": [{"events": [{"kind": "action", "id": "a1", "payoff": True}]}]}


def _payoff_at(at: int, count: int) -> dict[str, Any]:
    return {
        "shots": [
            {"id": f"s{i}", "action_ids": ["a1"] if i == at else []} for i in range(1, count + 1)
        ]
    }


def test_payoff_near_end_passes_a_payoff_last() -> None:
    assert check.payoff_near_end(_payoff_at(4, 4), _PAYOFF) == []


def test_payoff_near_end_passes_a_payoff_with_only_its_reaction_after() -> None:
    assert check.payoff_near_end(_payoff_at(3, 4), _PAYOFF) == []


def test_payoff_near_end_fails_a_payoff_with_two_shots_after() -> None:
    [problem] = check.payoff_near_end(_payoff_at(2, 4), _PAYOFF)
    assert problem.shot == "s2" and "followed by 2 shots (s3, s4)" in problem.why
    assert check.payoff_near_end(_payoff_at(2, 4), _PAYOFF, last=3) == []


def test_payoff_near_end_leaves_a_payoff_shown_nowhere() -> None:
    assert check.payoff_near_end(_payoff_at(0, 3), _PAYOFF) == []


def test_an_opt_in_rule_holds_only_in_a_style_that_names_it(tmp_path: Path) -> None:
    rule = knowledge.load_rule(
        write_rule(tmp_path, "primitive: payoff_near_end\nopt_in: true\nreason: x\n")
    )
    assert rule.opt_in and rule.tuned({"last": 3}).opt_in
    comedy = {r.id for r in knowledge.style("lively-comedy").ruleset(RULES)}
    ad = {r.id for r in knowledge.style("action-ad").ruleset(RULES)}
    assert {"loop-match", "payoff-near-end"} <= comedy
    assert not {"loop-match", "payoff-near-end"} & ad
    with pytest.raises(knowledge.KnowledgeError, match="opt_in must be true or false"):
        knowledge.load_rule(write_rule(tmp_path, "primitive: min_shots\nopt_in: 1\nreason: x\n"))


_PRODUCT: dict[str, Any] = {
    "cast": [{"id": "a"}, {"id": "jar", "product": {"names": ["Honeyco"]}}],
    "beats": [
        {
            "events": [
                {"kind": "line", "id": "l1", "speaker": "a", "text": "Try the honeyco, friend."},
                {"kind": "line", "id": "l2", "speaker": "a", "text": "Honeycomb is not it."},
            ]
        }
    ],
}
_NO_PRODUCT: dict[str, Any] = {**_PRODUCT, "cast": [{"id": "a"}, {"id": "jar"}]}


def _shot(n: int, start: float, length: float, *who: str, **more: Any) -> dict[str, Any]:
    frame = [{"who": w.split(":")[0], "where": (w.split(":") + ["center"])[1]} for w in who]
    return {"id": f"s{n}", "start_s": start, "length_s": length, "frame": frame, **more}


def test_product_early_passes_a_product_shown_by_the_limit() -> None:
    plan = {"shots": [_shot(1, 0, 3, "a"), _shot(2, 3, 2, "jar")]}
    assert check.product_early(plan, _PRODUCT, within_s=3.0) == []


def test_product_early_fails_a_product_shown_late_or_off_screen() -> None:
    plan = {"shots": [_shot(1, 0, 3, "a", "jar:off_screen"), _shot(2, 3, 2, "jar")]}
    [problem] = check.product_early(plan, _PRODUCT, within_s=2.0)
    assert "jar is shown first at 3 s; show it by 2 s" in problem.why
    [problem] = check.product_early({"shots": [_shot(1, 0, 3, "a")]}, _PRODUCT)
    assert "shown in no shot" in problem.why


def test_closing_hold_passes_a_held_static_or_slow_push() -> None:
    for move in ("static", "push_in"):
        plan = {"shots": [_shot(1, 0, 2, "a", move="pan"), _shot(2, 2, 2.0, "jar", move=move)]}
        assert check.closing_hold(plan, _PRODUCT, min_s=2.0) == []


def test_closing_hold_fails_a_short_or_moving_last_shot() -> None:
    plan = {"shots": [_shot(1, 0, 2, "a", move="static"), _shot(2, 2, 1.2, "jar", move="pan")]}
    problems = check.closing_hold(plan, _PRODUCT, min_s=2.0)
    assert [p.shot for p in problems] == ["s2", "s2"]
    assert "runs 1.2 s; hold it 2 s" in problems[0].why
    assert "moves by pan; close static or push_in" in problems[1].why
    plan["shots"][1].update(length_s=2.0, move="push_in")
    assert check.closing_hold(plan, _PRODUCT, slow_push=False)


def test_name_with_picture_wants_the_product_in_the_naming_shot() -> None:
    shown = {"shots": [_shot(1, 0, 2, "a", "jar", line_ids=["l1"])]}
    assert check.name_with_picture(shown, _PRODUCT) == []
    hidden = {"shots": [_shot(1, 0, 2, "a", "jar:off_screen", line_ids=["l1"])]}
    [problem] = check.name_with_picture(hidden, _PRODUCT)
    assert problem.shot == "s1" and "line l1 names jar" in problem.why


def test_name_with_picture_matches_the_whole_name_only() -> None:
    plan = {"shots": [_shot(1, 0, 2, "a", line_ids=["l2"])]}  # "Honeycomb" is not "Honeyco"
    assert check.name_with_picture(plan, _PRODUCT) == []


def test_a_script_without_a_product_is_never_failed() -> None:
    plan = {"shots": [_shot(1, 0, 9, "a", move="whip_pan", line_ids=["l1"])]}
    assert check.product_early(plan, _NO_PRODUCT) == []
    assert check.closing_hold(plan, _NO_PRODUCT) == []
    assert check.name_with_picture(plan, _NO_PRODUCT) == []


def test_the_product_rules_are_on_in_no_style() -> None:
    product = {"product-early", "closing-hold", "name-with-picture"}
    assert product <= {r.id for r in RULES if r.opt_in}
    for style in knowledge.styles():
        assert not product & {r.id for r in style.ruleset(RULES)}, style.id


def test_a_script_with_a_product_is_valid() -> None:
    script = json.loads(
        (ROOT / "examples/rules/product-early/pass/shown-first.json").read_text("utf-8")
    )["script"]
    contracts.validate(script, "script")
    script["cast"][-1]["product"] = {"names": []}
    with pytest.raises(contracts.ContractError):
        contracts.validate(script, "script")


# T27: a long episode told in parts.
LONG = ROOT / "examples" / "long"
EPISODE = next(e for e in knowledge.examples("lively-comedy-long", kind="styles") if e.passes)


def _episode() -> tuple[check.Doc, check.Doc]:
    return json.loads(json.dumps(EPISODE.plan)), EPISODE.script


def _rule(rule_id: str) -> check.Rule:
    return next(r for r in RULES if r.id == rule_id)


def test_the_long_episode_passes_its_style_and_fails_the_short_one() -> None:
    plan, script = _episode()
    long = knowledge.style("lively-comedy-long").ruleset(RULES)
    assert check.run(plan, script, long) == []
    assert {"breaks", "held-frame"} <= {r.id for r in long}
    assert not {"breaks", "held-frame"} & {
        r.id for r in knowledge.style("lively-comedy").ruleset(RULES)
    }  # opt-in: short reels are not told about parts


def test_a_long_part_without_a_change_of_size_or_angle_fails() -> None:
    plan, script = _episode()
    part = next(p for p in plan["parts"] if p["kind"] == "bridge")
    beats = set(next(p for p in script["parts"] if p["id"] == part["id"])["beats"])
    held = [s for s in plan["shots"] if s["beat_id"] in beats]
    for shot in held:
        shot.update(size="medium", angle="eye", length_s=shot["length_s"] * 4)
    failures = check.run(plan, script, [_rule("held-frame")])
    assert [f.shot for f in failures] == [held[0]["id"]]
    assert "change the size or angle by 90 s" in failures[0].why
    held[1]["angle"] = "low"  # one change in the part, every stretch under 90 s
    assert check.run(plan, script, [_rule("held-frame")]) == []


def test_breaks_fall_between_parts() -> None:
    plan, script = _episode()
    rule = [_rule("breaks")]
    starts = {p["id"]: p["start_s"] for p in plan["parts"]}
    assert check.run(plan, script, rule) == []
    plan["breaks"] = [{"part_id": "m4", "at_s": starts["m4"] + 1.2}]  # inside its first line
    assert "never falls in a line or a joke" in check.run(plan, script, rule)[0].why
    plan["breaks"] = [{"part_id": "open", "at_s": 0}]
    assert "opens no stretch" in check.run(plan, script, rule)[0].why
    plan["breaks"] = [{"part_id": p, "at_s": starts[p]} for p in ("m3", "br3")]  # too close
    assert any("breaks come 90 s apart" in f.why for f in check.run(plan, script, rule))
    plan["breaks"] = []
    assert "without a break" in check.run(plan, script, rule)[0].why


def test_a_short_script_has_no_breaks_to_mark() -> None:
    plan = json.loads((SAMPLES / "shotplan.v1.json").read_text(encoding="utf-8"))
    assert check.run(plan, knowledge.sample_script(), [_rule("breaks")]) == []


def test_hook_and_payoff_hold_in_each_part() -> None:
    plan, script = _episode()
    style = {r.id: r for r in knowledge.style("lively-comedy-long").ruleset(RULES)}
    m3 = [s for s in plan["shots"] if s["beat_id"].startswith("m3-")]
    first, reaction = m3[0], m3[-1]
    first["beat_id"] = "m3-t"  # the moment opens on its build, not its hook
    reaction.update(beat_id="m3-p")
    plan["shots"].insert(plan["shots"].index(reaction), dict(reaction, id="extra"))
    rules = [style["hook-first"], style["payoff-near-end"]]
    failed = {(f.rule, f.shot) for f in check.run(plan, script, rules)}
    payoff = next(s for s in m3 if "m3-x" in s.get("action_ids", []))
    assert failed == {("hook-first", first["id"]), ("payoff-near-end", payoff["id"])}
    whole = [_rule("hook-first"), _rule("payoff-near-end")]  # the short style's reading
    assert check.run(plan, script, whole) == []


def test_parts_hold_every_beat_once_in_order() -> None:
    script = json.loads((LONG / "script.json").read_text(encoding="utf-8"))
    contracts.validate(script, "script")
    script["parts"][1]["beats"].reverse()
    with pytest.raises(contracts.ContractError, match="every beat once, in order"):
        contracts.validate(script, "script")


def test_a_plan_names_only_the_scripts_parts() -> None:
    plan, script = _episode()
    plan["breaks"] = [{"part_id": "nope", "at_s": 10}]
    with pytest.raises(contracts.ContractError, match="unknown part 'nope'"):
        contracts.validate(plan, "plan", script=script)
