import copy
import json
from pathlib import Path
from typing import Any

import pytest

from director import contracts
from director.cli import main

SAMPLES = Path(__file__).resolve().parents[1] / "schema" / "samples"


def sample(name: str) -> Any:
    return json.loads((SAMPLES / f"{name}.v1.json").read_text(encoding="utf-8"))


def problems(doc: Any, kind: str, script: Any = None) -> list[str]:
    with pytest.raises(contracts.ContractError) as err:
        contracts.validate(doc, kind, "doc", script)
    return err.value.problems


@pytest.mark.parametrize(("kind", "name"), [("script", "script"), ("plan", "shotplan")])
def test_samples_pass(kind: str, name: str) -> None:
    assert str(contracts.validate(sample(name), kind)) == f"{name}/v1"


def test_findings_sample_passes() -> None:
    assert str(contracts.validate(sample("findings"), "findings")) == "findings/v1"


@pytest.mark.parametrize("video_id", ["-abc_DEF123", "_abc-DEF123"])
def test_findings_video_id_may_start_with_dash_or_underscore(video_id: str) -> None:
    doc = sample("findings")
    doc["findings"][0]["source"]["video_id"] = video_id
    contracts.validate(doc, "findings")


def test_findings_other_ids_still_refuse_a_leading_dash() -> None:
    doc = sample("findings")
    doc["findings"][0]["source"]["episode_id"] = "-ep001"
    assert problems(doc, "findings")


def test_plan_passes_against_its_script() -> None:
    contracts.validate(sample("shotplan"), "plan", script=sample("script"))


def test_minor_is_read_by_the_major() -> None:
    plan = sample("shotplan")
    plan["contract"] = "shotplan/v1.3"
    assert contracts.validate(plan, "plan").major == 1


def test_wrong_major_is_refused() -> None:
    plan = sample("shotplan")
    plan["contract"] = "shotplan/v2"
    assert problems(plan, "plan") == [
        "unknown major 'shotplan/v2'; this director reads shotplan/v1"
    ]


def test_wrong_contract_name_is_refused() -> None:
    assert "expected shotplan/v<major>" in problems(sample("script"), "plan")[0]


def test_missing_shot_id_fails() -> None:
    plan = sample("shotplan")
    del plan["shots"][1]["id"]
    assert problems(plan, "plan") == ["shots[1]: 'id' is a required property"]


def test_missing_line_id_fails() -> None:
    script = sample("script")
    del script["beats"][0]["events"][1]["id"]
    assert problems(script, "script")[0].startswith("beats[0].events[1]:")


def test_shot_pointing_at_unknown_line_fails() -> None:
    plan = sample("shotplan")
    plan["shots"][2]["line_ids"] = ["l9"]
    assert problems(plan, "plan", sample("script")) == [
        "shots[2].line_ids: unknown line 'l9' in the script"
    ]


def test_unknown_beat_action_and_cast_fail() -> None:
    plan = sample("shotplan")
    plan["shots"][0]["beat_id"] = "b9"
    plan["shots"][3]["action_ids"] = ["a9"]
    plan["shots"][4]["frame"][0]["who"] = "nobody"
    assert problems(plan, "plan", sample("script")) == [
        "shots[0].beat_id: unknown beat 'b9' in the script",
        "shots[3].action_ids: unknown action 'a9' in the script",
        "shots[4].frame: unknown cast 'nobody' in the script",
    ]


def test_plan_for_another_script_fails() -> None:
    plan = sample("shotplan")
    plan["script_id"] = "other"
    assert problems(plan, "plan", sample("script")) == [
        "script_id: 'other' but the script is 'sample-001'"
    ]


def test_duplicate_ids_and_order_fail() -> None:
    plan = sample("shotplan")
    plan["shots"][1]["id"] = "s1"
    plan["shots"][4]["start_s"] = 1
    assert problems(plan, "plan") == [
        "shots: id 's1' is used twice",
        "shots[4]: starts before the shot ahead of it",
    ]
    script = sample("script")
    script["beats"][1]["events"][0]["id"] = "l1"
    assert problems(script, "script") == ["beats: id 'l1' is used twice"]


def test_speaker_outside_the_cast_fails() -> None:
    script = copy.deepcopy(sample("script"))
    script["beats"][0]["events"][0]["speaker"] = "z"
    assert problems(script, "script") == ["beats[0].events[0]: 'z' is not in the cast"]


def test_cli_ok(capsys: pytest.CaptureFixture[str]) -> None:
    plan = SAMPLES / "shotplan.v1.json"
    assert main(["validate", "plan", str(plan), "--script", str(SAMPLES / "script.v1.json")]) == 0
    assert capsys.readouterr().out.strip() == f"{plan}: ok (shotplan/v1)"


def test_cli_reports_problems(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    plan = sample("shotplan")
    plan["contract"] = "shotplan/v7"
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    assert main(["validate", "plan", str(path)]) == 1
    err = capsys.readouterr().err
    assert f"{path}: invalid" in err
    assert "unknown major 'shotplan/v7'" in err


def test_cli_bad_json_and_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert main(["validate", "script", str(bad)]) == 1
    assert main(["validate", "script", str(tmp_path / "none.json")]) == 1
    err = capsys.readouterr().err
    assert "not JSON" in err
    assert "file not found" in err


def test_cli_script_flag_only_for_plans(capsys: pytest.CaptureFixture[str]) -> None:
    script = str(SAMPLES / "script.v1.json")
    assert main(["validate", "script", script, "--script", script]) == 2
