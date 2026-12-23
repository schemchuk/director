"""T06: direct a script through a fake runner; CI never calls Claude."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from brain.claude import Claude, ClaudeError, Job, Run

from director import api, contracts, direct, knowledge, parts
from director.cli import main
from director.resources import data_dir

SAMPLES = data_dir("schema") / "samples"
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


def _sample(name: str) -> Any:
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))


GOOD = {"shots": _sample("shotplan.v1.json")["shots"]}
# The whole reel in one fixed frame: the shape of the bland reel (AC2).
BAD = {
    "shots": [
        {
            "id": "s1",
            "beat_id": "b1",
            "start_s": 0,
            "length_s": 12,
            "size": "wide",
            "angle": "eye",
            "move": "static",
            "frame": [{"who": "a", "where": "left"}, {"who": "b", "where": "right"}],
            "action": "They argue at the table.",
            "line_ids": ["l1", "l2", "l3"],
            "transition": "end",
        }
    ]
}


class Fake:
    """Answers in turn; records every task it was given."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.tasks: list[str] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        assert job.name == "direct"
        self.tasks.append(task)
        return self.answers.pop(0)


def _direct(fake: Fake, style: str = "lively-comedy") -> direct.Direction:
    return direct.direct(_sample("script.v1.json"), style, fake, now=lambda: NOW)


def test_good_first_answer_passes_at_once() -> None:
    fake = Fake(GOOD)
    result = _direct(fake)
    assert result.ok and result.tries == 1
    plan = result.plan
    assert plan["contract"] == "shotplan/v1"
    assert plan["id"] == "plan-sample-001-lively-comedy-20261204T120000Z"
    assert plan["style"] == "lively-comedy" and plan["script_id"] == "sample-001"
    assert plan["length_s"] == 12 and plan["format"] == {"aspect": "9:16"}


def test_bad_answer_is_rewritten_with_its_failures() -> None:
    fake = Fake(BAD, GOOD)
    result = _direct(fake)
    assert result.ok and result.tries == 2
    assert "Your last plan" not in fake.tasks[0]
    assert "# Why it failed" in fake.tasks[1]
    assert "not-one-frame" in fake.tasks[1] and "line-has-shot" in fake.tasks[1]
    assert [bool(h) for h in result.history] == [True, False]


def test_three_bad_answers_end_with_failures() -> None:
    fake = Fake(BAD, BAD, BAD, GOOD)
    result = _direct(fake)
    assert not result.ok and result.tries == direct.MAX_TRIES == 3
    assert len(fake.answers) == 1  # no fourth question
    rules = {f.rule for f in result.failures}
    assert {"not-one-frame", "line-has-shot", "payoff-has-shot"} <= rules
    assert result.as_dict()["ok"] is False


def test_plan_off_the_contract_fails_as_contract() -> None:
    off = {"shots": [{**GOOD["shots"][0], "beat_id": "nope"}, *GOOD["shots"][1:]]}
    result = _direct(Fake(off, off, off))
    assert not result.ok
    assert all(f.rule == "contract" for f in result.failures)
    assert "unknown beat 'nope'" in result.failures[0].why


def test_task_holds_style_rules_craft_and_script() -> None:
    fake = Fake(GOOD, GOOD, GOOD)  # the comedy sample is too slow for the ad: no matter here
    _direct(fake, "action-ad")
    text = fake.tasks[0]
    style = knowledge.style("action-ad")
    assert f"# Style: {style.name}" in text
    for rule in style.ruleset(knowledge.rules()):
        assert f"`{rule.id}`" in text
    for note in knowledge.craft():
        assert f"# {note.title}" in text
    assert '"id": "sample-001"' in text


def test_answer_schema_is_the_contract_shot() -> None:
    answer = json.loads((data_dir("prompts") / "direct.schema.json").read_text("utf-8"))
    plan = json.loads((data_dir("schema") / "shotplan.v1.json").read_text("utf-8"))
    assert "$schema" not in answer and "$ref" not in json.dumps(answer)

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if node.get("$ref") == "#/$defs/id":
                rest = {k: v for k, v in node.items() if k != "$ref"}
                return {**rest, **plan["$defs"]["id"]}
            return {k: inline(v) for k, v in node.items()}
        if isinstance(node, list):
            return [inline(v) for v in node]
        return node

    shot = inline(plan["$defs"]["shot"])
    shot["properties"].pop("cost")
    assert answer["properties"]["shots"]["items"] == shot


def test_runner_reads_the_directors_prompt() -> None:
    """The real runner wiring, with `claude` itself faked."""
    seen: dict[str, Any] = {}

    def runner(args: Any, stdin: str, cwd: Path, timeout: int) -> Run:
        seen["args"], seen["stdin"] = list(args), stdin
        body = {"subtype": "success", "is_error": False, "structured_output": GOOD}
        return Run(0, json.dumps(body))

    runner_claude: Claude = direct.claude()
    runner_claude.runner = runner
    result = direct.direct(_sample("script.v1.json"), "lively-comedy", runner_claude)
    assert result.ok
    assert seen["stdin"].startswith("# Direct: a script into a shot plan")
    assert seen["args"][seen["args"].index("--tools") + 1] == ""


def _write(tmp_path: Path, name: str, doc: Any) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_cli_direct_writes_the_plan(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    out = tmp_path / "plan.json"
    code = main(["direct", str(script), "--out", str(out)], asker=Fake(GOOD))
    assert code == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["ok"] is True and printed["failures"] == []
    assert json.loads(out.read_text("utf-8")) == printed["plan"]
    assert main(["check", str(out), "--script", str(script)]) == 0


def test_cli_direct_fails_after_three(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    assert main(["direct", str(script)], asker=Fake(BAD, BAD, BAD)) == 1
    captured = capsys.readouterr()
    assert json.loads(captured.out)["ok"] is False
    assert "fail" in captured.err and "3 answer(s)" in captured.err


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--style", "nope"], "not in the catalogue"),
        (["--contract", "v9"], "unknown major"),
    ],
)
def test_cli_direct_refuses_bad_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], args: list[str], message: str
) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    assert main(["direct", str(script), *args], asker=Fake()) == 2
    assert message in capsys.readouterr().err


def test_cli_direct_reports_a_model_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class Broken:
        def ask(self, job: Job, task: str) -> dict[str, Any]:
            raise ClaudeError("direct: claude failed: boom")

    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    assert main(["direct", str(script)], asker=Broken()) == 3
    assert "boom" in capsys.readouterr().err


# --- T15: `--avoid`, what the caller's engine cannot render --------------------------------


def test_avoid_rule_reads_fields_and_values() -> None:
    from director import check

    rule = check.avoid_rule(["angle:overhead,pov", "move:crane", "move: orbit"])
    assert rule is not None
    assert rule.params == {"values": {"angle": ["overhead", "pov"], "move": ["crane", "orbit"]}}
    assert "overhead" in rule.reason
    assert check.avoid_rule([]) is None
    with pytest.raises(ValueError, match="field one of"):
        check.avoid_rule(["lens:wide"])


def test_avoided_value_fails_and_goes_back() -> None:
    from director import check

    rule = check.avoid_rule(["angle:high"])
    assert rule is not None
    fake = Fake(GOOD, GOOD, GOOD)
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert not result.ok and result.tries == 3
    assert [f.rule for f in result.failures] == ["avoid"]
    assert result.failures[0].shot == "s1"
    assert "angle high" in fake.tasks[0] and "angle high is not rendered" in fake.tasks[1]


def test_cli_avoid_on_direct_and_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    out = tmp_path / "plan.json"
    assert (
        main(["direct", str(script), "--out", str(out), "--avoid", "move:orbit"], asker=Fake(GOOD))
        == 0
    )
    assert main(["check", str(out), "--script", str(script), "--avoid", "move:push_in"]) == 1
    assert "move push_in is not rendered" in capsys.readouterr().out
    assert main(["check", str(out), "--script", str(script), "--avoid", "lens"]) == 2


def test_sound_id_follows_assemblys_rule() -> None:
    from director import check

    assert check.sound_id("Plate scrape") == "plate-scrape"
    assert check.sound_id("  door: knock!! ") == "door-knock"


def test_sounds_rule_passes_known_and_fails_unknown_sounds() -> None:
    from director import check

    plan = _sample("shotplan.v1.json")
    script = _sample("script.v1.json")
    used = sorted({s["sound"] for s in plan["shots"] if s.get("sound")})
    assert used  # the sample names sounds
    known = check.sounds_rule([",".join(used), "knock"])
    assert known is not None and "knock" in known.params["ids"]
    assert check.run(plan, script, [known]) == []
    narrow = check.sounds_rule([used[0]])
    assert narrow is not None
    failures = check.run(plan, script, [narrow])
    assert failures and {f.rule for f in failures} == {"sounds"}
    assert all("not one of the project's sounds" in f.why for f in failures)
    assert check.sounds_rule([]) is None and check.sounds_rule([" , "]) is None


def test_sounds_go_to_the_model_and_failures_back() -> None:
    from director import check

    rule = check.sounds_rule(["knock"])
    assert rule is not None
    fake = Fake(GOOD, GOOD, GOOD)
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert not result.ok and {f.rule for f in result.failures} == {"sounds"}
    assert "only these sounds: knock" in fake.tasks[0]
    assert "is not one of the project's sounds" in fake.tasks[1]


def test_cli_sounds_on_direct_and_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    out = tmp_path / "plan.json"
    used = ",".join(s["sound"] for s in GOOD["shots"] if s.get("sound"))
    args = ["direct", str(script), "--out", str(out), "--sounds", used]
    assert main(args, asker=Fake(GOOD)) == 0
    assert main(["check", str(out), "--script", str(script), "--sounds", used]) == 0
    capsys.readouterr()
    assert main(["check", str(out), "--script", str(script), "--sounds", "knock"]) == 1
    assert "is not one of the project's sounds" in capsys.readouterr().out


# --- T17: movements the project has (`--moves`, shotplan/v1.1 `moves`) ---

MOVES = ["walk", "wave", "head_shake"]
MOVE_EXAMPLES = sorted(
    (Path(__file__).resolve().parents[1] / "examples" / "moves").glob("*/*.json")
)


def _with_moves() -> dict[str, Any]:
    shots = json.loads(json.dumps(GOOD["shots"]))
    shots[0]["moves"] = [{"who": "a", "move": "walk"}]
    shots[2]["moves"] = [{"who": "b", "move": "head_shake"}]
    return {"shots": shots}


@pytest.mark.parametrize("path", MOVE_EXAMPLES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_moves_examples_meet_their_verdict(path: Path) -> None:
    from director import check, contracts

    doc = json.loads(path.read_text(encoding="utf-8"))
    script = _sample("script.v1.json")
    contracts.validate(doc["plan"], "plan", script=script)  # fails by rule, not schema
    rule = check.moves_rule(doc["moves"])
    assert rule is not None
    failures = check.run(doc["plan"], script, [rule])
    if path.parent.name == "pass":
        assert not failures, [str(f) for f in failures]
    else:
        assert failures and {f.rule for f in failures} == {"moves"}
        assert all("not one of the project's movements" in f.why for f in failures)


def test_both_verdicts_have_examples() -> None:
    assert {p.parent.name for p in MOVE_EXAMPLES} == {"pass", "fail"}


def test_moves_rule_reads_the_list() -> None:
    from director import check

    rule = check.moves_rule(["walk, wave", "walk", "head_shake"])
    assert rule is not None and rule.params["ids"] == MOVES
    assert check.moves_rule([]) is None and check.moves_rule([" , "]) is None


def test_moves_need_a_cast_id_and_old_plans_stay_valid() -> None:
    from director import contracts

    script = _sample("script.v1.json")
    old = _sample("shotplan.v1.json")
    contracts.validate(old, "plan", script=script)  # no `moves`: still valid
    new = {**old, "contract": "shotplan/v1.1", "shots": _with_moves()["shots"]}
    contracts.validate(new, "plan", script=script)
    new["shots"][0]["moves"] = [{"who": "nobody", "move": "walk"}]
    with pytest.raises(contracts.ContractError, match="unknown cast 'nobody'"):
        contracts.validate(new, "plan", script=script)


def test_directed_with_the_list_returns_moves_from_it() -> None:
    from director import check

    rule = check.moves_rule(MOVES)
    assert rule is not None
    fake = Fake(_with_moves())
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert result.ok and result.plan["contract"] == "shotplan/v1.1"
    used = {m["move"] for s in result.plan["shots"] for m in s.get("moves", [])}
    assert used and used <= set(MOVES)
    assert "only these movements: walk, wave, head_shake" in fake.tasks[0]


def test_a_movement_outside_the_list_goes_back_to_the_model() -> None:
    from director import check

    rule = check.moves_rule(["wave"])
    assert rule is not None
    fake = Fake(_with_moves(), _with_moves(), _with_moves())
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert not result.ok and {f.rule for f in result.failures} == {"moves"}
    assert "is not one of the project's movements" in fake.tasks[1]


def test_without_moves_nothing_changes() -> None:
    result = direct.direct(_sample("script.v1.json"), "lively-comedy", Fake(GOOD), now=lambda: NOW)
    assert result.ok and result.plan["contract"] == "shotplan/v1"


def test_cli_moves_on_direct_and_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    out = tmp_path / "plan.json"
    args = ["direct", str(script), "--out", str(out), "--moves", "walk,head_shake"]
    assert main(args, asker=Fake(_with_moves())) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["contract"] == "shotplan/v1.1"
    assert main(["check", str(out), "--script", str(script), "--moves", "walk,head_shake"]) == 0
    capsys.readouterr()
    assert main(["check", str(out), "--script", str(script), "--moves", "wave"]) == 1
    assert "is not one of the project's movements" in capsys.readouterr().out


# --- T19: a walk has a direction (`from`, `to`, shotplan/v1.2) ---


def _walking(**where: str) -> dict[str, Any]:
    plan = _with_moves()
    plan["shots"][0]["moves"] = [{"who": "a", "move": "walk", **where}]
    return plan


def test_a_walk_with_a_direction_makes_a_v12_plan() -> None:
    from director import check

    rule = check.moves_rule(MOVES)
    assert rule is not None
    result = direct.direct(
        _sample("script.v1.json"),
        "lively-comedy",
        Fake(_walking(**{"from": "left", "to": "right"})),
        now=lambda: NOW,
        extra=(rule,),
    )
    assert result.ok and result.plan["contract"] == "shotplan/v1.2"


def test_a_walk_that_does_not_change_place_goes_back_to_the_model() -> None:
    from director import check

    rule = check.moves_rule(MOVES)
    assert rule is not None
    same = _walking(**{"from": "left", "to": "left"})
    fake = Fake(same, same, same)
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert not result.ok and "changes place" in fake.tasks[1]


def test_from_and_to_come_together_and_are_place_words() -> None:
    from director import check, contracts

    script = _sample("script.v1.json")
    base = {**_sample("shotplan.v1.json"), "contract": "shotplan/v1.2"}
    off = {**base, "shots": _walking(**{"from": "left", "to": "off_screen"})["shots"]}
    with pytest.raises(contracts.ContractError):
        contracts.validate(off, "plan", script=script)
    rule = check.moves_rule(MOVES)
    assert rule is not None
    for where in ({"from": "left"}, {"to": "right"}):
        failures = check.run(base | _walking(**where), script, [rule])
        assert any("come together" in f.why for f in failures)
    ok = {**base, "shots": _walking(**{"from": "background", "to": "foreground"})["shots"]}
    contracts.validate(ok, "plan", script=script)


# --- T20: places the project has (`--places`, shotplan/v1.3 `place`) ---

PLACE_EXAMPLES = sorted(
    (Path(__file__).resolve().parents[1] / "examples" / "places").glob("*/*.json")
)
PLACES = [
    {"id": "kitchen", "about": "A small kitchen with a table by the window; morning light."},
    {"id": "cellar", "about": "A cold cellar under the house, in winter."},
]


def _placed(*where: str) -> dict[str, Any]:
    shots = json.loads(json.dumps(GOOD["shots"]))
    for shot, place in zip(shots, where, strict=False):
        shot["place"] = place
    return {"shots": shots}


def _places_file(tmp_path: Path, entries: Any = None) -> Path:
    import yaml

    path = tmp_path / "places.yaml"
    path.write_text(yaml.safe_dump(PLACES if entries is None else entries), encoding="utf-8")
    return path


@pytest.mark.parametrize("path", PLACE_EXAMPLES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_places_examples_meet_their_verdict(path: Path) -> None:
    from director import check, contracts

    doc = json.loads(path.read_text(encoding="utf-8"))
    script = _sample("script.v1.json")
    contracts.validate(doc["plan"], "plan", script=script)  # fails by rule, not schema
    rule = check.places_rule(doc["places"])
    assert rule is not None
    failures = check.run(doc["plan"], script, [rule])
    if path.parent.name == "pass":
        assert not failures, [str(f) for f in failures]
    else:
        assert failures and {f.rule for f in failures} == {"places"}


def test_places_examples_have_both_verdicts() -> None:
    assert {p.parent.name for p in PLACE_EXAMPLES} == {"pass", "fail"}


def test_places_rule_reads_the_list_and_refuses_a_bad_one() -> None:
    from director import check

    rule = check.places_rule(PLACES)
    assert rule is not None and rule.params["ids"] == ["kitchen", "cellar"]
    assert "`cellar`: A cold cellar under the house, in winter." in rule.reason
    assert check.places_rule(None) is None and check.places_rule([]) is None
    for bad, why in (
        ({"kitchen": "x"}, "a list"),
        ([{"id": "kitchen"}], "exactly `id` and `about`"),
        ([{"id": "a kitchen", "about": "x"}], "not an id"),
        ([{"id": "kitchen", "about": " "}], "empty"),
        ([PLACES[0], PLACES[0]], "twice"),
    ):
        with pytest.raises(ValueError, match=why):
            check.places_rule(bad)


def test_directed_with_places_gives_every_shot_a_listed_place() -> None:
    from director import check

    rule = check.places_rule(PLACES)
    assert rule is not None
    every = ["kitchen"] * len(GOOD["shots"])
    fake = Fake(_placed(*every))
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert result.ok and result.plan["contract"] == "shotplan/v1.3"
    assert all(s["place"] in {"kitchen", "cellar"} for s in result.plan["shots"])
    assert "A cold cellar under the house, in winter." in fake.tasks[0]


def test_a_missing_or_unknown_place_goes_back_to_the_model() -> None:
    from director import check

    rule = check.places_rule(PLACES)
    assert rule is not None
    bad = _placed("kitchen", "garden")  # s2 unknown, s3.. none
    fake = Fake(bad, bad, bad)
    result = direct.direct(
        _sample("script.v1.json"), "lively-comedy", fake, now=lambda: NOW, extra=(rule,)
    )
    assert not result.ok and {f.rule for f in result.failures} == {"places"}
    assert "'garden' is not one of the project's places" in fake.tasks[1]
    assert "the shot has no `place`" in fake.tasks[1]


def test_place_is_an_id_and_old_plans_stay_valid() -> None:
    from director import contracts

    script = _sample("script.v1.json")
    old = _sample("shotplan.v1.json")
    contracts.validate(old, "plan", script=script)
    new = {**old, "contract": "shotplan/v1.3", "shots": _placed("kitchen", "cellar")["shots"]}
    contracts.validate(new, "plan", script=script)
    new["shots"][0]["place"] = "a kitchen"
    with pytest.raises(contracts.ContractError):
        contracts.validate(new, "plan", script=script)


def test_the_contract_minor_follows_what_the_shots_hold() -> None:
    shots = _placed("kitchen")["shots"]
    assert direct.minor(GOOD["shots"]) == "v1"
    assert direct.minor(_with_moves()["shots"]) == "v1.1"
    assert direct.minor(_walking(**{"from": "left", "to": "right"})["shots"]) == "v1.2"
    assert direct.minor(shots) == "v1.3"


def test_cli_places_on_direct_and_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _write(tmp_path, "script.json", _sample("script.v1.json"))
    places = _places_file(tmp_path)
    out = tmp_path / "plan.json"
    every = ["kitchen"] * len(GOOD["shots"])
    args = ["direct", str(script), "--out", str(out), "--places", str(places)]
    assert main(args, asker=Fake(_placed(*every))) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["contract"] == "shotplan/v1.3"
    assert main(["check", str(out), "--script", str(script), "--places", str(places)]) == 0
    only_cellar = _places_file(tmp_path, [PLACES[1]])
    capsys.readouterr()
    assert main(["check", str(out), "--script", str(script), "--places", str(only_cellar)]) == 1
    assert "is not one of the project's places" in capsys.readouterr().out
    missing = tmp_path / "nope.yaml"
    assert main(["check", str(out), "--script", str(script), "--places", str(missing)]) == 2
    broken = _places_file(tmp_path, [{"id": "kitchen"}])
    assert main(["check", str(out), "--script", str(script), "--places", str(broken)]) == 2


# T27: a long episode told in parts, a reel's stored plan reused inside it.
LONG = Path(__file__).resolve().parents[1] / "examples" / "long"
EPISODE = next(e for e in knowledge.examples("lively-comedy-long", kind="styles") if e.passes)
GOOD_LONG = {
    "shots": EPISODE.plan["shots"],
    "breaks": [b["part_id"] for b in EPISODE.plan["breaks"]],
}


def _long(name: str = "script.json") -> Any:
    return json.loads((LONG / name).read_text(encoding="utf-8"))


def _kept() -> tuple[direct.Kept, ...]:
    return api.kept_parts(_long(), [(LONG / "reel-002.plan.json", LONG / "reel-002.script.json")])


def test_parts_in_give_a_plan_with_parts_and_breaks() -> None:
    fake = Fake(GOOD_LONG)
    result = direct.direct(_long(), "lively-comedy-long", fake, now=lambda: NOW)
    assert result.ok and result.tries == 1, [str(f) for f in result.failures]
    plan = result.plan
    assert plan["contract"] == "shotplan/v1.4"
    assert [p["id"] for p in plan["parts"]] == [p["id"] for p in _long()["parts"]]
    assert plan["breaks"] == EPISODE.plan["breaks"]
    assert 240 <= plan["length_s"] <= 360  # 4-6 minutes
    assert "# Parts" in fake.tasks[0] and "`m2` (moment)" in fake.tasks[0]
    assert "kept from reel `reel-002`" in fake.tasks[0]
    contracts.validate(plan, "plan", script=_long())


def test_a_short_script_gets_no_parts() -> None:
    result = _direct(Fake(GOOD))
    assert "parts" not in result.plan and "breaks" not in result.plan
    assert "# Parts" not in direct.task(
        _sample("script.v1.json"), knowledge.style("lively-comedy"), [], []
    )


def test_a_rewrite_of_a_long_plan_carries_its_breaks() -> None:
    no_breaks = {"shots": GOOD_LONG["shots"]}
    fake = Fake(no_breaks, GOOD_LONG)
    result = direct.direct(_long(), "lively-comedy-long", fake, now=lambda: NOW)
    assert result.ok and result.tries == 2
    assert "without a break" in fake.tasks[1] and '"breaks": []' in fake.tasks[1]


def test_a_reels_stored_plan_is_reused_inside_the_episode() -> None:
    kept = _kept()
    reel = _long("reel-002.plan.json")
    fake = Fake(GOOD_LONG)
    result = direct.direct(_long(), "lively-comedy-long", fake, now=lambda: NOW, kept=kept)
    assert result.ok, [str(f) for f in result.failures]
    plan = result.plan
    m2 = [s for s in plan["shots"] if s["beat_id"].startswith("m2-")]
    assert [s["id"] for s in m2] == [f"m2.{s['id']}" for s in reel["shots"]]
    assert [(s["size"], s["move"], s["length_s"]) for s in m2] == [
        (s["size"], s["move"], s["length_s"]) for s in reel["shots"]
    ]
    assert m2[0]["line_ids"] == ["l8"] and m2[0]["beat_id"] == "m2-h"  # the long script's ids
    assert m2[4]["action_ids"] == ["m2-x"] and m2[-1]["transition"] == "cut"  # loop undone
    part = next(p for p in plan["parts"] if p["id"] == "m2")
    assert part["from_plan"] == reel["id"] and part["start_s"] == m2[0]["start_s"]
    for before, shot in zip(plan["shots"], plan["shots"][1:], strict=False):
        assert shot["start_s"] == pytest.approx(before["start_s"] + before["length_s"])
    assert "# Part `m2` is kept from its reel" in fake.tasks[0]
    contracts.validate(plan, "plan", script=_long())


def test_a_reel_that_does_not_fit_its_part_is_refused() -> None:
    reel = _long("reel-002.script.json")
    reel["beats"][0]["events"][0]["text"] = "A line the episode never kept."
    with pytest.raises(ValueError, match="reel line r1 .* is not in the part"):
        parts.readdress(_long(), _long()["parts"][3], reel, _long("reel-002.plan.json"))
    plan = _long("reel-002.plan.json")
    plan["shots"] = [s for s in plan["shots"] if "r3" not in s.get("line_ids", [])]
    with pytest.raises(ValueError, match="lack l10 of the part"):
        parts.readdress(_long(), _long()["parts"][3], _long("reel-002.script.json"), plan)


def test_a_reel_with_no_part_is_refused(tmp_path: Path) -> None:
    other = {**_long("reel-002.script.json"), "id": "reel-999"}
    plan = {**_long("reel-002.plan.json"), "script_id": "reel-999"}
    pair = (_write(tmp_path, "plan.json", plan), _write(tmp_path, "script.json", other))
    with pytest.raises(api.InputError, match="no part of the script is kept from reel-999"):
        api.kept_parts(_long(), [pair])


def test_cli_direct_reuses_a_reel(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "plan.json"
    reuse = [str(LONG / "reel-002.plan.json"), str(LONG / "reel-002.script.json")]
    args = ["direct", str(LONG / "script.json"), "--out", str(out), "--reuse", *reuse]
    assert main(args, asker=Fake(GOOD_LONG)) == 0
    plan = json.loads(out.read_text("utf-8"))
    assert any(p.get("from_plan") for p in plan["parts"])
    capsys.readouterr()
    assert main(["check", str(out), "--script", str(LONG / "script.json")]) == 0


def test_without_sounds_a_cyrillic_sound_is_refused_and_english_passes() -> None:
    """T29: Hivewood's 023-025 plans said "тріск полум'я"; assembly found no id in it."""
    from director import api, check

    rules = api.call_rules([])
    assert [r.id for r in rules] == ["sounds_english"]
    assert [r.id for r in api.call_rules([], ["knock"])] == ["sounds"]
    plan = _sample("shotplan.v1.json")
    script = _sample("script.v1.json")
    plan["shots"][0]["sound"] = "fire crackling, a flash on each pack"
    assert check.run(plan, script, list(rules)) == []
    plan["shots"][0]["sound"] = "тріск полум'я"
    plan["shots"][1]["sound"] = "fire, тріск"
    failures = check.run(plan, script, list(rules))
    assert {f.rule for f in failures} == {"sounds_english"} and len(failures) == 2
    assert all("is not in English" in f.why for f in failures)


def test_the_model_is_told_english_sounds() -> None:
    from director import api

    fake = Fake(GOOD, GOOD, GOOD)
    direct.direct(
        _sample("script.v1.json"),
        "lively-comedy",
        fake,
        now=lambda: NOW,
        extra=api.call_rules([]),
    )
    assert "few plain words in English" in fake.tasks[0]
