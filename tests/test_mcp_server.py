"""T08: the plugin's MCP tools on the generic sample (fake runner), in process and over stdio."""

import json
import os
import shutil
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import anyio
import pytest
from brain.claude import ClaudeError, Job
from mcp import Client, StdioServerParameters

from director import api, knowledge
from director.mcp_server import build
from director.resources import data_dir, repo_dir

SAMPLES = data_dir("schema") / "samples"
SCRIPT = SAMPLES / "script.v1.json"
PLAN = SAMPLES / "shotplan.v1.json"
GOOD = {"shots": json.loads(PLAN.read_text(encoding="utf-8"))["shots"]}
LAUNCHER = repo_dir() / "plugin" / "bin" / "director"

Call = Callable[[str, dict[str, Any]], Awaitable[Any]]


class Fake:
    """Answers in turn; fails like the model when out of answers."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        assert job.name == "direct" and "# Script" in task
        if not self.answers:
            raise ClaudeError("no answer")
        return self.answers.pop(0)


def session(target: Any, steps: Callable[[Call], Awaitable[None]]) -> None:
    """One client session; `call` raises RuntimeError on a tool error."""

    async def go() -> None:
        async with Client(target) as client:

            async def call(tool: str, args: dict[str, Any]) -> Any:
                result = await client.call_tool(tool, args)
                if result.is_error:
                    raise RuntimeError(" ".join(getattr(c, "text", "") for c in result.content))
                data = result.structured_content
                assert data is not None
                return data["result"] if set(data) == {"result"} else data

            await steps(call)

    anyio.run(go)


def served(*answers: dict[str, Any]) -> Any:
    fake = Fake(*answers)
    return build(lambda: fake)


def test_lists_the_four_tools() -> None:
    names: list[str] = []

    async def go() -> None:
        async with Client(served()) as client:
            names.extend(t.name for t in (await client.list_tools()).tools)

    anyio.run(go)
    assert sorted(names) == ["check", "direct", "lessons", "styles"]


def test_styles_and_lessons() -> None:
    async def steps(call: Call) -> None:
        found = await call("styles", {})
        assert [s["id"] for s in found] == [s.id for s in knowledge.styles()]
        assert {"name", "summary", "pace", "rules"} <= set(found[0])
        assert await call("lessons", {}) == api.kept_lessons()

    session(served(), steps)


def test_check_passes_the_sample_and_fails_on_avoid() -> None:
    async def steps(call: Call) -> None:
        verdict = await call("check", {"plan": str(PLAN), "script": str(SCRIPT)})
        assert verdict["ok"] and verdict["failures"] == []
        assert "line-has-shot" in verdict["rules"]
        used = json.loads(PLAN.read_text(encoding="utf-8"))["shots"][0]["angle"]
        avoided = await call(
            "check", {"plan": str(PLAN), "script": str(SCRIPT), "avoid": [f"angle:{used}"]}
        )
        assert not avoided["ok"]
        assert {f["rule"] for f in avoided["failures"]} == {"avoid"}
        unheard = await call(
            "check", {"plan": str(PLAN), "script": str(SCRIPT), "sounds": ["knock"]}
        )
        assert {f["rule"] for f in unheard["failures"]} == {"sounds"}
        unmoved = await call("check", {"plan": str(PLAN), "script": str(SCRIPT), "moves": ["walk"]})
        assert unmoved["ok"]  # the sample plan has no `moves`
        places = Path(os.environ.get("TMPDIR", "/tmp")) / "director-test-places.yaml"
        places.write_text("- id: kitchen\n  about: A small kitchen.\n", encoding="utf-8")
        unplaced = await call(
            "check", {"plan": str(PLAN), "script": str(SCRIPT), "places": str(places)}
        )
        assert {f["rule"] for f in unplaced["failures"]} == {"places"}  # no shot has a place

    session(served(), steps)


def test_check_reports_bad_input_as_tool_errors(tmp_path: Path) -> None:
    async def steps(call: Call) -> None:
        with pytest.raises(RuntimeError, match="not in the catalogue"):
            await call("check", {"plan": str(PLAN), "script": str(SCRIPT), "style": "nope"})
        with pytest.raises(RuntimeError, match="avoid|field"):
            await call("check", {"plan": str(PLAN), "script": str(SCRIPT), "avoid": ["x"]})
        with pytest.raises(RuntimeError, match="invalid|No such file|not found"):
            await call("check", {"plan": str(tmp_path / "none.json"), "script": str(SCRIPT)})

    session(served(), steps)


def test_direct_writes_a_passing_plan(tmp_path: Path) -> None:
    out = tmp_path / "plan.json"

    async def steps(call: Call) -> None:
        result = await call(
            "direct", {"script": str(SCRIPT), "style": "lively-comedy", "out": str(out)}
        )
        assert result["ok"] and result["tries"] == 1 and result["failures"] == []
        assert result["out"] == str(out)
        assert json.loads(out.read_text(encoding="utf-8")) == result["plan"]
        assert result["plan"]["style"] == "lively-comedy"

    session(served(GOOD), steps)


def test_direct_model_error_is_a_tool_error() -> None:
    async def steps(call: Call) -> None:
        with pytest.raises(RuntimeError, match="model error"):
            await call("direct", {"script": str(SCRIPT), "style": "lively-comedy"})

    session(served(), steps)


@pytest.mark.skipif(shutil.which("uv") is None, reason="the launcher runs through uv")
def test_the_plugin_launcher_serves_styles_over_stdio(tmp_path: Path) -> None:
    """What a session in another project does: start the plugin's server, list the styles."""
    env = {**os.environ, "DIRECTOR_ROOT": str(repo_dir())}
    params = StdioServerParameters(command=str(LAUNCHER), args=["mcp"], env=env, cwd=tmp_path)

    async def steps(call: Call) -> None:
        found = await call("styles", {})
        assert [s["id"] for s in found] == [s.id for s in knowledge.styles()]

    session(params, steps)
